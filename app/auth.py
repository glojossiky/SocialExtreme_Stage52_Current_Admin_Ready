from datetime import datetime, timedelta
import hashlib, secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, current_user, login_required
from . import db
from .models import User, SecurityToken, UserSession, SecurityEvent
from werkzeug.security import generate_password_hash
import pyotp

bp=Blueprint('auth',__name__,url_prefix='/auth')

def now(): return datetime.now()
def hash_token(raw): return hashlib.sha256(raw.encode()).hexdigest()
def client_ip(): return request.headers.get('X-Forwarded-For', request.remote_addr or '')[:64]

def security_event(user, event_type, severity='info', details=''):
    db.session.add(SecurityEvent(user_id=user.id if user else None,event_type=event_type,severity=severity,details=details,ip_address=client_ip()))

def create_token(user, purpose, minutes=30):
    raw=secrets.token_urlsafe(48)
    db.session.add(SecurityToken(user_id=user.id,token_hash=hash_token(raw),purpose=purpose,expires_at=now()+timedelta(minutes=minutes)))
    return raw

@bp.route('/register',methods=['GET','POST'])
def register():
    if current_user.is_authenticated:return redirect('/')
    if request.method=='POST':
        u=request.form.get('username','').strip().lower(); e=request.form.get('email','').strip().lower(); p=request.form.get('password','')
        if len(p)<8: flash('Password must be at least 8 characters.','error')
        elif User.query.filter((User.username==u)|(User.email==e)).first(): flash('Username or email already exists.','error')
        else:
            x=User(username=u,email=e,display_name=u); x.password_hash=generate_password_hash(p); db.session.add(x); db.session.flush()
            raw=create_token(x,'email_verify',1440); security_event(x,'account_registered',details='Email verification token generated.')
            db.session.commit(); login_user(x); session['verification_token_preview']=raw
            flash('Account created. Verify your email using the verification link shown in your security settings during development.','success'); return redirect(url_for('auth.security'))
    return render_template('auth.html',mode='register')

@bp.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        x=User.query.filter_by(email=email).first()
        if not x:
            security_event(None,'login_failed','warning','Unknown email login attempt.'); db.session.commit(); flash('Invalid login details.','error'); return render_template('auth.html',mode='login')
        if not x.is_active_account: flash('This account is disabled.','error'); return render_template('auth.html',mode='login')
        if x.locked_until and x.locked_until > now(): flash('Account temporarily locked. Please try again later.','error'); return render_template('auth.html',mode='login')
        if not x.check_password(password):
            x.failed_login_count += 1
            if x.failed_login_count >= 5:
                x.locked_until=now()+timedelta(minutes=15); security_event(x,'account_temporarily_locked','high','Five consecutive failed login attempts.')
            else: security_event(x,'login_failed','warning','Invalid password.')
            db.session.commit(); flash('Invalid login details.','error'); return render_template('auth.html',mode='login')
        if x.two_factor_enabled:
            session['pending_2fa_user_id']=x.id; session['remember_login']=True; return redirect(url_for('auth.verify_2fa'))
        x.failed_login_count=0; x.locked_until=None; x.last_login_at=now(); x.last_login_ip=client_ip(); db.session.commit()
        login_user(x,remember=True); security_event(x,'login_success',details='Password login successful.'); db.session.commit(); return redirect('/')
    return render_template('auth.html',mode='login')

@bp.route('/verify-2fa',methods=['GET','POST'])
def verify_2fa():
    uid=session.get('pending_2fa_user_id'); x=db.session.get(User,uid) if uid else None
    if not x or not x.is_active_account:
        session.pop('pending_2fa_user_id', None)
        return redirect(url_for('auth.login'))
    if request.method=='POST':
        code=request.form.get('code','').replace(' ','')
        if x.two_factor_secret and pyotp.TOTP(x.two_factor_secret).verify(code,valid_window=1):
            session.pop('pending_2fa_user_id',None); x.failed_login_count=0; x.locked_until=None; x.last_login_at=now(); x.last_login_ip=client_ip(); db.session.commit(); login_user(x,remember=True); security_event(x,'2fa_success'); db.session.commit(); return redirect('/')
        security_event(x,'2fa_failed','warning','Invalid authenticator code.'); db.session.commit(); flash('Invalid verification code.','error')
    return render_template('security.html', mode='2fa_verify', user=x)

@bp.route('/logout',methods=['POST'])
def logout(): logout_user(); session.pop('pending_2fa_user_id',None); return redirect('/')

@bp.route('/security',methods=['GET'])
@login_required
def security():
    preview=session.pop('verification_token_preview',None)
    return render_template('security.html',mode='settings',user=current_user,verification_token_preview=preview)

@bp.post('/change-password')
@login_required
def change_password():
    old=request.form.get('current_password',''); new=request.form.get('new_password',''); confirm=request.form.get('confirm_password','')
    if not current_user.check_password(old): flash('Current password is incorrect.','error')
    elif len(new)<8: flash('New password must be at least 8 characters.','error')
    elif new!=confirm: flash('New passwords do not match.','error')
    else:
        current_user.set_password(new); security_event(current_user,'password_changed','info','Password changed by the account owner.'); db.session.commit(); flash('Password changed successfully.','success')
    return redirect(url_for('auth.security'))

@bp.post('/request-reset')
def request_reset():
    email=request.form.get('email','').strip().lower(); x=User.query.filter_by(email=email).first(); raw=None
    if x:
        raw=create_token(x,'password_reset',30); security_event(x,'password_reset_requested'); db.session.commit()
    session['reset_token_preview']=raw
    return redirect(url_for('auth.reset_preview'))

@bp.get('/reset-preview')
def reset_preview():
    raw=session.pop('reset_token_preview',None)
    return render_template('security.html',mode='reset_preview',reset_token=raw)

@bp.route('/reset/<token>',methods=['GET','POST'])
def reset_password(token):
    row=SecurityToken.query.filter_by(token_hash=hash_token(token),purpose='password_reset',used_at=None).first()
    if not row or row.expires_at<=now(): flash('This reset link is invalid or expired.','error'); return redirect(url_for('auth.login'))
    if request.method=='POST':
        new=request.form.get('new_password',''); confirm=request.form.get('confirm_password','')
        if len(new)<8: flash('Password must be at least 8 characters.','error')
        elif new!=confirm: flash('Passwords do not match.','error')
        else:
            row.user.set_password(new); row.used_at=now(); security_event(row.user,'password_reset_completed'); db.session.commit(); flash('Password reset completed.','success'); return redirect(url_for('auth.login'))
    return render_template('security.html',mode='reset',token=token)

@bp.post('/verify-email')
@login_required
def verify_email():
    token=request.form.get('token','').strip(); row=SecurityToken.query.filter_by(token_hash=hash_token(token),purpose='email_verify',used_at=None,user_id=current_user.id).first()
    if not row or row.expires_at<=now(): flash('Verification token is invalid or expired.','error')
    else:
        current_user.email_verified=True; row.used_at=now(); security_event(current_user,'email_verified'); db.session.commit(); flash('Email marked as verified.','success')
    return redirect(url_for('auth.security'))

@bp.post('/2fa/setup')
@login_required
def setup_2fa():
    if current_user.two_factor_enabled: flash('Two-factor authentication is already enabled.','info'); return redirect(url_for('auth.security'))
    secret=pyotp.random_base32(); session['pending_2fa_secret']=secret
    return render_template('security.html',mode='2fa_setup',secret=secret,otp_uri=pyotp.TOTP(secret).provisioning_uri(name=current_user.email,issuer_name='Social Extreme'))

@bp.post('/2fa/enable')
@login_required
def enable_2fa():
    secret=session.get('pending_2fa_secret'); code=request.form.get('code','').replace(' ','')
    if not secret or not pyotp.TOTP(secret).verify(code,valid_window=1): flash('Invalid authenticator code.','error'); return redirect(url_for('auth.security'))
    current_user.two_factor_secret=secret; current_user.two_factor_enabled=True; session.pop('pending_2fa_secret',None); security_event(current_user,'2fa_enabled'); db.session.commit(); flash('Two-factor authentication enabled.','success'); return redirect(url_for('auth.security'))

@bp.post('/2fa/disable')
@login_required
def disable_2fa():
    current_user.two_factor_enabled=False; current_user.two_factor_secret=None; security_event(current_user,'2fa_disabled','warning'); db.session.commit(); flash('Two-factor authentication disabled.','success'); return redirect(url_for('auth.security'))

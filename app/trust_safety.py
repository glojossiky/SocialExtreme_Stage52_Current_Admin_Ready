import hashlib, json, secrets
from datetime import datetime, timezone
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort, jsonify, current_app
from flask_login import login_required, current_user
from . import db
from .models import User, UserSession, Report, SecurityEvent, AuditLog, now

bp=Blueprint('trust_safety', __name__, url_prefix='/trust')


def client_ip():
    return (request.headers.get('X-Forwarded-For') or request.remote_addr or '')[:64]


def hash_secret(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def security_event(event_type, severity='info', details='', user_id=None):
    db.session.add(SecurityEvent(user_id=user_id, event_type=event_type, severity=severity,
                                 details=details[:2000], ip_address=client_ip()))


@bp.get('/settings')
@login_required
def settings():
    sessions=UserSession.query.filter_by(user_id=current_user.id, revoked_at=None).order_by(UserSession.last_seen_at.desc()).limit(50).all()
    return render_template('trust_settings.html', sessions=sessions)


@bp.post('/session/revoke/<int:session_id>')
@login_required
def revoke_session(session_id):
    row=UserSession.query.filter_by(id=session_id, user_id=current_user.id, revoked_at=None).first_or_404()
    row.revoked_at=now(); security_event('session_revoked','info','User revoked a device session.',current_user.id)
    db.session.commit(); flash('Session revoked.','success'); return redirect(url_for('trust_safety.settings'))


@bp.post('/report')
@login_required
def report():
    target_type=request.form.get('target_type','').strip()[:40]
    reason=request.form.get('reason','').strip()[:120]
    try: target_id=int(request.form.get('target_id','0'))
    except ValueError: target_id=0
    if not target_type or target_id<=0 or not reason:
        flash('A target and reason are required.','error'); return redirect(request.referrer or '/')
    db.session.add(Report(reporter_id=current_user.id,target_type=target_type,target_id=target_id,reason=reason,status='open'))
    security_event('content_report_created','info',f'{target_type}:{target_id}',current_user.id)
    db.session.commit(); flash('Report submitted for review.','success'); return redirect(request.referrer or '/')


@bp.get('/privacy')
@login_required
def privacy():
    return render_template('privacy_controls.html')


@bp.get('/export')
@login_required
def export_data():
    from .models import Post, AnalyticsEvent, Notification, MediaAsset
    payload={
        'exported_at': datetime.now(timezone.utc).isoformat(),
        'account': {'id':current_user.id,'username':current_user.username,'email':current_user.email,'created_at':str(current_user.created_at)},
        'posts':[{'id':p.id,'body':p.body,'created_at':str(p.created_at)} for p in Post.query.filter_by(user_id=current_user.id).all()],
        'notifications':[{'id':n.id,'kind':n.kind,'message':n.message,'created_at':str(n.created_at)} for n in Notification.query.filter_by(user_id=current_user.id).all()],
        'media':[{'id':m.id,'original_name':m.original_name,'media_type':m.media_type,'size_bytes':m.size_bytes,'created_at':str(m.created_at)} for m in MediaAsset.query.filter_by(owner_id=current_user.id).all()],
        'analytics':[{'name':a.name,'metadata':a.metadata_dict,'created_at':str(a.created_at)} for a in AnalyticsEvent.query.filter_by(user_id=current_user.id).limit(5000).all()],
    }
    security_event('privacy_export_requested','info','Account data export generated.',current_user.id); db.session.commit()
    return jsonify(payload)


@bp.post('/delete-account')
@login_required
def delete_account():
    confirmation=request.form.get('confirmation','').strip().upper()
    if confirmation!='DELETE':
        flash('Type DELETE to confirm account deletion.','error'); return redirect(url_for('trust_safety.privacy'))
    user=current_user
    user.is_active_account=False
    user.email=f'deleted-{user.id}-{secrets.token_hex(6)}@deleted.invalid'
    user.username=f'deleted_{user.id}_{secrets.token_hex(4)}'
    user.display_name='Deleted User'
    user.password_hash=secrets.token_hex(32)
    security_event('account_deletion_requested','high','Account deactivated and anonymized.',user.id)
    db.session.commit()
    from flask_login import logout_user
    logout_user(); flash('Your account has been deactivated and anonymized.','success'); return redirect('/')


@bp.get('/api-key')
@login_required
def api_key_page():
    return render_template('api_security.html')


@bp.post('/api-key')
@login_required
def create_api_key():
    from .models import APIKey
    label=request.form.get('label','My application').strip()[:100] or 'My application'
    raw='sxt_'+secrets.token_urlsafe(32)
    row=APIKey(user_id=current_user.id,label=label,key_hash=hash_secret(raw),key_prefix=raw[:12],active=True)
    db.session.add(row); security_event('api_key_created','warning','New API key created.',current_user.id); db.session.commit()
    return render_template('api_security.html',new_key=raw,keys=APIKey.query.filter_by(user_id=current_user.id).order_by(APIKey.created_at.desc()).all())


@bp.post('/api-key/<int:key_id>/revoke')
@login_required
def revoke_api_key(key_id):
    from .models import APIKey
    row=APIKey.query.filter_by(id=key_id,user_id=current_user.id,active=True).first_or_404(); row.active=False; row.revoked_at=now()
    security_event('api_key_revoked','warning','API key revoked.',current_user.id); db.session.commit(); flash('API key revoked.','success'); return redirect(url_for('trust_safety.api_key_page'))

import secrets
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from . import db
from .models import CreatorProfile, CreatorContent, CreatorTip, CreatorSubscription, CreatorEarning, CreatorPayout, Post, User, PaymentTransaction, Notification, SecurityEvent, now
from .payments import _process_webhook, sandbox_signature

bp=Blueprint('creator', __name__, url_prefix='/creator')

def profile_for(user_id):
    p=CreatorProfile.query.filter_by(user_id=user_id).first()
    if not p:
        p=CreatorProfile(user_id=user_id); db.session.add(p); db.session.flush()
    return p

def minor(raw):
    try:
        n=int(round(float(raw)*100))
        return n if n>0 else None
    except (TypeError,ValueError): return None

def audit(kind,details):
    db.session.add(SecurityEvent(user_id=current_user.id,event_type=kind,severity='info',details=details,ip_address=request.remote_addr or ''))

def fee(gross,bps): return (gross*bps + 9999)//10000

@bp.get('/')
@login_required
def dashboard():
    profile=profile_for(current_user.id)
    earnings=CreatorEarning.query.filter_by(creator_id=current_user.id).order_by(CreatorEarning.created_at.desc()).limit(50).all()
    tips=CreatorTip.query.filter_by(creator_id=current_user.id).order_by(CreatorTip.created_at.desc()).limit(20).all()
    payouts=CreatorPayout.query.filter_by(creator_id=current_user.id).order_by(CreatorPayout.created_at.desc()).limit(20).all()
    posts=CreatorContent.query.filter_by(creator_id=current_user.id).order_by(CreatorContent.created_at.desc()).limit(20).all()
    gross=sum(x.gross_minor for x in earnings if x.status in ('pending','settled'))
    net=sum(x.net_minor for x in earnings if x.status in ('pending','settled'))
    return render_template('creator.html',profile=profile,earnings=earnings,tips=tips,payouts=payouts,posts=posts,gross=gross,net=net)

@bp.post('/settings')
@login_required
def settings():
    p=profile_for(current_user.id)
    p.display_title=request.form.get('display_title','Creator').strip()[:160] or 'Creator'
    p.bio=request.form.get('bio','').strip()[:1000]
    p.tip_enabled=request.form.get('tip_enabled')=='on'
    p.paid_content_enabled=request.form.get('paid_content_enabled')=='on'
    p.subscription_enabled=request.form.get('subscription_enabled')=='on'
    price=minor(request.form.get('monthly_price','0')) or 0
    p.monthly_price_minor=price; p.updated_at=now()
    db.session.commit(); flash('Creator settings saved.','success'); return redirect(url_for('creator.dashboard'))

@bp.post('/content')
@login_required
def content():
    p=profile_for(current_user.id)
    if not p.paid_content_enabled: flash('Paid content is disabled in your creator settings.','error'); return redirect(url_for('creator.dashboard'))
    post_id=request.form.get('post_id','').strip(); price=minor(request.form.get('price'))
    try: post_id=int(post_id)
    except ValueError: post_id=0
    post=db.session.get(Post,post_id)
    if not post or post.user_id!=current_user.id or not price: flash('Choose one of your posts and enter a valid price.','error'); return redirect(url_for('creator.dashboard'))
    item=CreatorContent.query.filter_by(post_id=post.id).first()
    if not item: item=CreatorContent(creator_id=current_user.id,post_id=post.id)
    item.price_minor=price; item.is_paid=True; item.status='published'; db.session.add(item); db.session.commit(); flash('Post monetization enabled.','success'); return redirect(url_for('creator.dashboard'))

@bp.post('/tip')
@login_required
def tip():
    username=request.form.get('username','').strip().lower(); amount=minor(request.form.get('amount')); msg=request.form.get('message','').strip()[:500]
    creator=User.query.filter_by(username=username).first()
    if not creator or creator.id==current_user.id: flash('Choose another creator.','error'); return redirect(url_for('creator.dashboard'))
    cp=CreatorProfile.query.filter_by(user_id=creator.id).first()
    if not cp or not cp.enabled or not cp.tip_enabled: flash('This creator is not accepting tips.','error'); return redirect(url_for('creator.dashboard'))
    if not amount: flash('Enter a valid tip amount.','error'); return redirect(url_for('creator.dashboard'))
    idem=request.form.get('idempotency_key','').strip() or secrets.token_urlsafe(18)
    if CreatorTip.query.filter_by(idempotency_key=idem).first(): flash('Duplicate tip request ignored.','success'); return redirect(url_for('creator.dashboard'))
    tx=PaymentTransaction(user_id=current_user.id,kind='creator_tip',status='pending',amount_minor=amount,currency='NGN',provider='sandbox',provider_reference=f'SBX-TIP-{secrets.token_hex(8).upper()}',idempotency_key='tip:'+idem,description=f'Tip for @{creator.username}')
    db.session.add(tx); db.session.flush()
    t=CreatorTip(sender_id=current_user.id,creator_id=creator.id,amount_minor=amount,currency='NGN',message=msg,status='pending',payment_transaction_id=tx.id,idempotency_key=idem)
    db.session.add(t); audit('creator_tip_created',f'tip={t.id} creator={creator.id} amount={amount}'); db.session.commit()
    flash(f'Sandbox tip #{t.id} created. No real money was charged.','success'); return redirect(url_for('creator.dashboard'))

@bp.post('/subscribe')
@login_required
def subscribe():
    username=request.form.get('username','').strip().lower(); creator=User.query.filter_by(username=username).first()
    if not creator or creator.id==current_user.id: flash('Choose another creator.','error'); return redirect(url_for('creator.dashboard'))
    cp=CreatorProfile.query.filter_by(user_id=creator.id).first()
    if not cp or not cp.subscription_enabled or cp.monthly_price_minor<=0: flash('This creator does not offer paid subscriptions.','error'); return redirect(url_for('creator.dashboard'))
    sub=CreatorSubscription.query.filter_by(subscriber_id=current_user.id,creator_id=creator.id).first()
    if sub and sub.status=='active': flash('You are already subscribed.','error'); return redirect(url_for('creator.dashboard'))
    idem=f'sub:{current_user.id}:{creator.id}'
    tx=PaymentTransaction(user_id=current_user.id,kind='creator_subscription',status='pending',amount_minor=cp.monthly_price_minor,currency='NGN',provider='sandbox',provider_reference=f'SBX-SUB-{secrets.token_hex(8).upper()}',idempotency_key=idem,description=f'Subscription to @{creator.username}')
    db.session.add(tx); db.session.flush()
    if not sub: sub=CreatorSubscription(subscriber_id=current_user.id,creator_id=creator.id,amount_minor=cp.monthly_price_minor)
    sub.amount_minor=cp.monthly_price_minor; sub.status='pending'; sub.payment_transaction_id=tx.id; sub.updated_at=now(); db.session.add(sub)
    audit('creator_subscription_created',f'subscription={sub.id} creator={creator.id}'); db.session.commit()
    flash(f'Sandbox subscription #{sub.id} created. No real money was charged.','success'); return redirect(url_for('creator.dashboard'))



def sandbox_succeed_tip(tip_id):
    t=db.session.get(CreatorTip,tip_id) or abort(404)
    if t.sender_id!=current_user.id: abort(403)
    tx=t.payment_transaction
    if not tx or tx.provider!='sandbox': abort(400)
    import json
    payload={'id':f'evt_{secrets.token_hex(10)}','type':'payment.succeeded','data':{'provider_reference':tx.provider_reference,'status':'succeeded'}}
    body=json.dumps(payload,separators=(',',':')).encode()
    msg,ok=_process_webhook('sandbox',body,sandbox_signature(body))
    flash(msg,'success' if ok else 'error'); return redirect(url_for('creator.dashboard'))

@bp.post('/sandbox/tip/<int:tip_id>/succeed')
@login_required
def succeed_tip(tip_id):
    return sandbox_succeed_tip(tip_id)

@bp.post('/sandbox/subscription/<int:subscription_id>/succeed')
@login_required
def succeed_subscription(subscription_id):
    sub=db.session.get(CreatorSubscription,subscription_id) or abort(404)
    if sub.subscriber_id!=current_user.id: abort(403)
    tx=sub.payment_transaction
    if not tx or tx.provider!='sandbox': abort(400)
    import json
    payload={'id':f'evt_{secrets.token_hex(10)}','type':'payment.succeeded','data':{'provider_reference':tx.provider_reference,'status':'succeeded'}}
    body=json.dumps(payload,separators=(',',':')).encode()
    msg,ok=_process_webhook('sandbox',body,sandbox_signature(body))
    flash(msg,'success' if ok else 'error'); return redirect(url_for('creator.dashboard'))

@bp.post('/payout')
@login_required
def payout():
    amount=minor(request.form.get('amount'))
    if not amount: flash('Enter a valid payout amount.','error'); return redirect(url_for('creator.dashboard'))
    available=sum(x.net_minor for x in CreatorEarning.query.filter_by(creator_id=current_user.id,status='settled').all())-sum(x.amount_minor for x in CreatorPayout.query.filter_by(creator_id=current_user.id,status='completed').all())-sum(x.amount_minor for x in CreatorPayout.query.filter_by(creator_id=current_user.id,status='requested').all())
    if amount>available: flash(f'Available creator payout balance is ₦{available/100:,.2f}.','error'); return redirect(url_for('creator.dashboard'))
    p=CreatorPayout(creator_id=current_user.id,amount_minor=amount,currency='NGN',status='requested',reference='CP-'+secrets.token_hex(10).upper())
    db.session.add(p); audit('creator_payout_requested',f'payout={p.id} amount={amount}'); db.session.commit(); flash(f'Creator payout request #{p.id} recorded. No real transfer was made.','success'); return redirect(url_for('creator.dashboard'))

@bp.get('/creator/<username>')
@login_required
def public_creator(username):
    creator=User.query.filter_by(username=username).first_or_404(); profile=profile_for(creator.id)
    posts=CreatorContent.query.filter_by(creator_id=creator.id,is_paid=True,status='published').order_by(CreatorContent.created_at.desc()).limit(30).all()
    return render_template('creator_public.html',creator=creator,profile=profile,posts=posts)

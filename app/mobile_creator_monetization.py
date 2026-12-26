import json, secrets
from flask import Blueprint, jsonify, request
from . import db
from .mobile_api import mobile_auth
from .models import CreatorProfile, CreatorSubscription, CreatorEarning, CreatorPayout, CreatorTip, User, Notification, now, PaymentTransaction
from .tokens import wallet_for, record

bp=Blueprint('mobile_creator_monetization',__name__,url_prefix='/api/v1/creator')

def profile(uid):
    p=CreatorProfile.query.filter_by(user_id=uid).first()
    if not p:
        p=CreatorProfile(user_id=uid); db.session.add(p); db.session.flush()
    return p

def money(raw):
    try:
        n=int(round(float(raw)*100)); return n if n>=100 else None
    except (TypeError,ValueError): return None

def base(uid):
    earnings=CreatorEarning.query.filter_by(creator_id=uid).order_by(CreatorEarning.created_at.desc()).limit(100).all()
    payouts=CreatorPayout.query.filter_by(creator_id=uid).all()
    settled=sum(x.net_minor for x in earnings if x.status=='settled')
    reserved=sum(x.amount_minor for x in payouts if x.status in ('requested','risk_review','processing'))
    return earnings,max(0,settled-reserved)

@bp.get('/dashboard')
@mobile_auth
def dashboard():
    uid=request.mobile_user.id; p=profile(uid); earnings,available=base(uid)
    subs=CreatorSubscription.query.filter_by(creator_id=uid,status='active').count()
    return jsonify(creator={'id':uid,'username':request.mobile_user.username,'display_title':p.display_title},monetization={'tips':p.tip_enabled,'paid_content':p.paid_content_enabled,'subscriptions':p.subscription_enabled,'monthly_price_minor':p.monthly_price_minor,'currency':'NGN'},earnings={'settled_minor':sum(x.net_minor for x in earnings if x.status=='settled'),'pending_minor':sum(x.net_minor for x in earnings if x.status=='pending'),'available_minor':available,'active_subscribers':subs})

@bp.get('/earnings')
@mobile_auth
def earnings():
    rows=CreatorEarning.query.filter_by(creator_id=request.mobile_user.id).order_by(CreatorEarning.created_at.desc()).limit(100).all()
    return jsonify(items=[{'id':x.id,'source_type':x.source_type,'gross_minor':x.gross_minor,'fee_minor':x.platform_fee_minor,'net_minor':x.net_minor,'currency':x.currency,'status':x.status,'created_at':x.created_at.isoformat()} for x in rows])

@bp.get('/subscribers')
@mobile_auth
def subscribers():
    rows=CreatorSubscription.query.filter_by(creator_id=request.mobile_user.id,status='active').order_by(CreatorSubscription.created_at.desc()).limit(200).all()
    return jsonify(items=[{'id':x.id,'username':x.subscriber.username,'display_name':x.subscriber.display_name,'period_end':x.current_period_end.isoformat() if x.current_period_end else None} for x in rows])

@bp.post('/tip')
@mobile_auth
def tip():
    data=request.get_json(silent=True) or {}; creator=User.query.filter_by(username=str(data.get('username','')).strip().lower()).first(); amount=money(data.get('amount'))
    if not creator or creator.id==request.mobile_user.id or not amount: return jsonify(error='invalid_creator_or_amount'),400
    cp=profile(creator.id)
    if not cp.enabled or not cp.tip_enabled: return jsonify(error='tips_disabled'),403
    idem=request.headers.get('Idempotency-Key','').strip() or secrets.token_urlsafe(18)
    if CreatorTip.query.filter_by(idempotency_key=idem).first(): return jsonify(ok=True,duplicate=True)
    tx=PaymentTransaction(user_id=request.mobile_user.id,kind='creator_tip',status='pending',amount_minor=amount,currency='NGN',provider='sandbox',provider_reference='S46M-TIP-'+secrets.token_hex(8).upper(),idempotency_key='s46m-tip:'+idem,description=f'Tip for @{creator.username}')
    db.session.add(tx); db.session.flush(); t=CreatorTip(sender_id=request.mobile_user.id,creator_id=creator.id,amount_minor=amount,currency='NGN',message=str(data.get('message',''))[:500],status='pending',payment_transaction_id=tx.id,idempotency_key=idem)
    db.session.add(t); db.session.commit(); return jsonify(ok=True,tip_id=t.id,status='pending',amount_minor=amount,currency='NGN',provider='sandbox'),201

@bp.post('/subscription')
@mobile_auth
def subscription():
    data=request.get_json(silent=True) or {}; creator=User.query.filter_by(username=str(data.get('username','')).strip().lower()).first()
    if not creator or creator.id==request.mobile_user.id: return jsonify(error='invalid_creator'),400
    cp=profile(creator.id)
    if not cp.subscription_enabled or cp.monthly_price_minor<=0: return jsonify(error='subscriptions_disabled'),403
    sub=CreatorSubscription.query.filter_by(subscriber_id=request.mobile_user.id,creator_id=creator.id).first()
    if sub and sub.status=='active': return jsonify(ok=True,already_subscribed=True,subscription_id=sub.id)
    idem=request.headers.get('Idempotency-Key','').strip() or f's46m-sub:{request.mobile_user.id}:{creator.id}'
    tx=PaymentTransaction(user_id=request.mobile_user.id,kind='creator_subscription',status='pending',amount_minor=cp.monthly_price_minor,currency='NGN',provider='sandbox',provider_reference='S46M-SUB-'+secrets.token_hex(8).upper(),idempotency_key=idem,description=f'Subscription to @{creator.username}')
    db.session.add(tx); db.session.flush()
    if not sub: sub=CreatorSubscription(subscriber_id=request.mobile_user.id,creator_id=creator.id,amount_minor=cp.monthly_price_minor)
    sub.amount_minor=cp.monthly_price_minor; sub.status='pending'; sub.payment_transaction_id=tx.id; sub.current_period_end=now()+__import__('datetime').timedelta(days=30); sub.updated_at=now(); db.session.add(sub); db.session.commit()
    return jsonify(ok=True,subscription_id=sub.id,status='pending',amount_minor=cp.monthly_price_minor,currency='NGN',provider='sandbox'),201

@bp.post('/live-gift')
@mobile_auth
def live_gift():
    data=request.get_json(silent=True) or {}
    try: bid=int(data.get('broadcast_id')); units=int(data.get('amount_units'))
    except (TypeError,ValueError): return jsonify(error='invalid_request'),400
    from .models import LiveBroadcastSession, BroadcastGift
    b=db.session.get(LiveBroadcastSession,bid)
    if not b or not b.is_live: return jsonify(error='broadcast_not_live'),409
    if b.owner_id==request.mobile_user.id or units<=0 or units>100000000: return jsonify(error='invalid_amount'),400
    idem=request.headers.get('Idempotency-Key','').strip() or secrets.token_urlsafe(18); ref='S46M-GIFT-'+idem
    if BroadcastGift.query.filter_by(reference=ref).first(): return jsonify(ok=True,duplicate=True)
    sender=wallet_for(request.mobile_user.id); receiver=wallet_for(b.owner_id); gift=BroadcastGift(broadcast_id=bid,sender_id=request.mobile_user.id,recipient_id=b.owner_id,amount_units=units,reference=ref,status='pending'); db.session.add(gift); db.session.flush()
    try:
        record(sender,'debit',units,'live_gift_sent',f'livegift:{gift.id}:sender',b.owner_id,{'broadcast_id':bid}); record(receiver,'credit',units,'live_gift_received',f'livegift:{gift.id}:receiver',request.mobile_user.id,{'broadcast_id':bid}); gift.status='completed'; db.session.add(Notification(user_id=b.owner_id,kind='live_gift',message=f'@{request.mobile_user.username} sent you {units} SXT.')); db.session.commit()
    except Exception as exc: db.session.rollback(); return jsonify(error=str(exc)),400
    return jsonify(ok=True,gift_id=gift.id,amount_units=units,status='completed'),201

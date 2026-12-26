import json, secrets
from datetime import timedelta
from flask import Blueprint, jsonify, request, render_template, abort
from flask_login import login_required, current_user
from . import db
from .models import (CreatorProfile, CreatorSubscription, CreatorEarning, CreatorPayout,
                     CreatorTip, CreatorContent, User, Post, BroadcastGift, Notification,
                     SecurityEvent, now)
from .tokens import wallet_for, record

bp = Blueprint('creator_monetization', __name__, url_prefix='/creator-monetization')


def _profile(uid):
    p = CreatorProfile.query.filter_by(user_id=uid).first()
    if not p:
        p = CreatorProfile(user_id=uid)
        db.session.add(p); db.session.flush()
    return p


def _audit(event, entity_type, entity_id, amount=None, details=None):
    db.session.add(SecurityEvent(user_id=current_user.id if current_user.is_authenticated else None,
        event_type=event, severity='info', details=json.dumps({'entity_type':entity_type,'entity_id':str(entity_id),'amount':amount, **(details or {})}),
        ip_address=request.remote_addr or ''))


def _money(raw, minimum=100):
    try:
        n = int(round(float(raw) * 100))
        return n if n >= minimum else None
    except (TypeError, ValueError):
        return None


def _json(raw):
    try: return json.loads(raw or '{}')
    except Exception: return {}


@bp.get('/api/dashboard')
@login_required
def dashboard_api():
    profile = _profile(current_user.id)
    earnings = CreatorEarning.query.filter_by(creator_id=current_user.id).order_by(CreatorEarning.created_at.desc()).limit(100).all()
    settled = sum(e.net_minor for e in earnings if e.status == 'settled')
    pending = sum(e.net_minor for e in earnings if e.status == 'pending')
    payouts = CreatorPayout.query.filter_by(creator_id=current_user.id).order_by(CreatorPayout.created_at.desc()).limit(30).all()
    active_subs = CreatorSubscription.query.filter_by(creator_id=current_user.id, status='active').count()
    return jsonify(creator={'id':current_user.id,'username':current_user.username,'display_title':profile.display_title},
                   monetization={'tips':profile.tip_enabled,'paid_content':profile.paid_content_enabled,'subscriptions':profile.subscription_enabled,
                                 'monthly_price_minor':profile.monthly_price_minor,'currency':'NGN'},
                   earnings={'settled_minor':settled,'pending_minor':pending,'available_minor':max(0, settled-sum(p.amount_minor for p in payouts if p.status in ('requested','risk_review','processing'))),
                             'active_subscribers':active_subs},
                   recent=[{'id':e.id,'source':e.source_type,'gross_minor':e.gross_minor,'fee_minor':e.platform_fee_minor,'net_minor':e.net_minor,'status':e.status,'created_at':e.created_at.isoformat()} for e in earnings[:30]])


@bp.post('/api/tip')
@login_required
def api_tip():
    data = request.get_json(silent=True) or {}
    creator = User.query.filter_by(username=str(data.get('username','')).strip().lower()).first()
    amount = _money(data.get('amount'))
    if not creator or creator.id == current_user.id or not amount: return jsonify(error='invalid_creator_or_amount'),400
    cp = _profile(creator.id)
    if not cp.enabled or not cp.tip_enabled: return jsonify(error='tips_disabled'),403
    idem = request.headers.get('Idempotency-Key','').strip() or str(data.get('idempotency_key','')).strip() or secrets.token_urlsafe(18)
    existing = CreatorTip.query.filter_by(idempotency_key=idem).first()
    if existing: return jsonify(ok=True,duplicate=True,tip_id=existing.id)
    # Payment remains provider-backed; this endpoint creates an auditable pending intent only.
    from .models import PaymentTransaction
    tx = PaymentTransaction(user_id=current_user.id, kind='creator_tip', status='pending', amount_minor=amount, currency='NGN',
        provider='sandbox', provider_reference='S46-TIP-'+secrets.token_hex(10).upper(), idempotency_key='s46-tip:'+idem,
        description=f'Tip for @{creator.username}')
    db.session.add(tx); db.session.flush()
    tip = CreatorTip(sender_id=current_user.id, creator_id=creator.id, amount_minor=amount, currency='NGN',
        message=str(data.get('message','')).strip()[:500], status='pending', payment_transaction_id=tx.id, idempotency_key=idem)
    db.session.add(tip); _audit('creator_tip_intent','creator_tip',tip.id,amount); db.session.commit()
    return jsonify(ok=True,tip_id=tip.id,status=tip.status,provider='sandbox',amount_minor=amount,currency='NGN'),201


@bp.post('/api/subscription')
@login_required
def api_subscription():
    data=request.get_json(silent=True) or {}
    creator=User.query.filter_by(username=str(data.get('username','')).strip().lower()).first()
    if not creator or creator.id==current_user.id: return jsonify(error='invalid_creator'),400
    cp=_profile(creator.id)
    if not cp.subscription_enabled or cp.monthly_price_minor<=0: return jsonify(error='subscriptions_disabled'),403
    sub=CreatorSubscription.query.filter_by(subscriber_id=current_user.id,creator_id=creator.id).first()
    if sub and sub.status=='active': return jsonify(ok=True,already_subscribed=True,subscription_id=sub.id)
    idem=request.headers.get('Idempotency-Key','').strip() or f's46-sub:{current_user.id}:{creator.id}'
    if sub and sub.payment_transaction_id:
        return jsonify(ok=True,pending=True,subscription_id=sub.id)
    from .models import PaymentTransaction
    tx=PaymentTransaction(user_id=current_user.id,kind='creator_subscription',status='pending',amount_minor=cp.monthly_price_minor,currency='NGN',provider='sandbox',
        provider_reference='S46-SUB-'+secrets.token_hex(10).upper(),idempotency_key=idem,description=f'Subscription to @{creator.username}')
    db.session.add(tx); db.session.flush()
    if not sub: sub=CreatorSubscription(subscriber_id=current_user.id,creator_id=creator.id,amount_minor=cp.monthly_price_minor)
    sub.amount_minor=cp.monthly_price_minor; sub.status='pending'; sub.payment_transaction_id=tx.id; sub.current_period_end=now()+timedelta(days=30); sub.updated_at=now()
    db.session.add(sub); _audit('creator_subscription_intent','creator_subscription',sub.id,cp.monthly_price_minor); db.session.commit()
    return jsonify(ok=True,subscription_id=sub.id,status='pending',amount_minor=cp.monthly_price_minor,currency='NGN',provider='sandbox'),201


@bp.post('/api/live-gift')
@login_required
def api_live_gift():
    data=request.get_json(silent=True) or {}
    try: broadcast_id=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return jsonify(error='invalid_broadcast'),400
    try: units=int(data.get('amount_units'))
    except (TypeError,ValueError): units=0
    if units<=0 or units>100000000: return jsonify(error='invalid_amount_units'),400
    from .models import LiveBroadcastSession
    b=db.session.get(LiveBroadcastSession,broadcast_id)
    if not b or not b.is_live: return jsonify(error='broadcast_not_live'),409
    if b.owner_id==current_user.id: return jsonify(error='cannot_gift_self'),400
    idem=request.headers.get('Idempotency-Key','').strip() or secrets.token_urlsafe(18)
    existing=BroadcastGift.query.filter_by(reference='S46-GIFT-'+idem).first()
    if existing: return jsonify(ok=True,duplicate=True,gift_id=existing.id)
    sender=wallet_for(current_user.id); receiver=wallet_for(b.owner_id)
    gift=BroadcastGift(broadcast_id=b.id,sender_id=current_user.id,recipient_id=b.owner_id,amount_units=units,reference='S46-GIFT-'+idem,status='pending')
    db.session.add(gift); db.session.flush()
    try:
        record(sender,'debit',units,'live_gift_sent',f'livegift:{gift.id}:sender',b.owner_id,{'broadcast_id':b.id})
        record(receiver,'credit',units,'live_gift_received',f'livegift:{gift.id}:receiver',current_user.id,{'broadcast_id':b.id})
        gift.status='completed'
        db.session.add(Notification(user_id=b.owner_id,kind='live_gift',message=f'@{current_user.username} sent you {units} SXT during your live broadcast.'))
        _audit('live_gift_settled','broadcast_gift',gift.id,units,{'broadcast_id':b.id})
        db.session.commit()
    except Exception as exc:
        db.session.rollback(); return jsonify(error=str(exc)),400
    return jsonify(ok=True,gift_id=gift.id,amount_units=units,status='completed'),201


@bp.get('/api/earnings')
@login_required
def earnings_api():
    rows=CreatorEarning.query.filter_by(creator_id=current_user.id).order_by(CreatorEarning.created_at.desc()).limit(100).all()
    return jsonify(items=[{'id':x.id,'source_type':x.source_type,'source_id':x.source_id,'gross_minor':x.gross_minor,'fee_minor':x.platform_fee_minor,
                           'net_minor':x.net_minor,'currency':x.currency,'status':x.status,'reference':x.reference,'created_at':x.created_at.isoformat()} for x in rows])


@bp.get('/api/subscribers')
@login_required
def subscribers_api():
    rows=CreatorSubscription.query.filter_by(creator_id=current_user.id,status='active').order_by(CreatorSubscription.created_at.desc()).limit(200).all()
    return jsonify(items=[{'id':x.id,'username':x.subscriber.username,'display_name':x.subscriber.display_name,'period_end':x.current_period_end.isoformat() if x.current_period_end else None} for x in rows])

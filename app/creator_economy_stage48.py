import json, secrets, hmac, hashlib, os
from datetime import timedelta
from flask import Blueprint, jsonify, request, abort
from flask_login import current_user, login_required
from . import db
from .models import (User, CreatorProfile, CreatorMembershipTier, CreatorMembership,
    CreatorSubscription, CreatorExclusiveContent, CreatorContent, CreatorOffer, CreatorSupporterBadge,
    CreatorPaidQuestion, CreatorEarning, PaymentTransaction, PaymentRefund, Notification, now)
from .mobile_api import mobile_auth

bp=Blueprint('creator_economy_stage48', __name__, url_prefix='/creator-economy')

def active_contract(uid, creator_id):
    return CreatorSubscriptionContract.query.filter_by(subscriber_id=uid, creator_id=creator_id).filter(CreatorSubscriptionContract.status.in_(['active','past_due'])).first()

def tier_for(creator_id, tier_id):
    return CreatorMembershipTier.query.filter_by(id=tier_id, creator_id=creator_id, is_active=True).first()

def entitlement(uid, creator_id, tier_id=None):
    c=active_contract(uid, creator_id)
    if not c or (c.current_period_end and c.current_period_end < now()): return False
    if tier_id is None: return True
    if c.tier_id == tier_id:
        return True
    requested_tier = db.session.get(CreatorMembershipTier, tier_id)
    return bool(c.tier and requested_tier and c.tier.price_minor >= requested_tier.price_minor)

def contract_json(c):
    return {'id':c.id,'creator_id':c.creator_id,'tier_id':c.tier_id,'tier_name':c.tier.name if c.tier else None,
            'status':c.status,'amount_minor':c.amount_minor,'currency':c.currency,
            'current_period_end':c.current_period_end.isoformat() if c.current_period_end else None,
            'next_charge_at':c.next_charge_at.isoformat() if c.next_charge_at else None,
            'cancel_at_period_end':c.cancel_at_period_end}

def create_contract(subscriber_id, creator_id, tier, offer=None):
    c=active_contract(subscriber_id,creator_id)
    if c: return c, False
    amount=tier.price_minor
    if offer: amount=discounted(amount,offer)
    c=CreatorSubscriptionContract(subscriber_id=subscriber_id,creator_id=creator_id,tier_id=tier.id,
        amount_minor=amount,currency=tier.currency,status='pending',auto_renew=True)
    db.session.add(c); db.session.flush(); return c, True

def discounted(amount, offer):
    value=max(0, amount - ((amount*offer.discount_bps+9999)//10000) - offer.fixed_discount_minor)
    return value

def issue_badge(creator_id, supporter_id):
    badge=CreatorSupporterBadge.query.filter_by(creator_id=creator_id,supporter_id=supporter_id,badge_code='supporter').first()
    if not badge:
        badge=CreatorSupporterBadge(creator_id=creator_id,supporter_id=supporter_id,badge_code='supporter',level=1,source='subscription',active=True); db.session.add(badge)
    else: badge.active=True
    return badge

def sync_legacy(c):
    legacy=CreatorSubscription.query.filter_by(subscriber_id=c.subscriber_id,creator_id=c.creator_id).first()
    if not legacy: legacy=CreatorSubscription(subscriber_id=c.subscriber_id,creator_id=c.creator_id,amount_minor=c.amount_minor,currency=c.currency)
    legacy.amount_minor=c.amount_minor; legacy.status='active' if c.status=='active' else c.status; legacy.current_period_end=c.current_period_end; legacy.payment_transaction_id=c.payment_transaction_id; db.session.add(legacy)
    return legacy

def sync_membership(c):
    m=CreatorMembership.query.filter_by(tier_id=c.tier_id,member_id=c.subscriber_id).first()
    if not m: m=CreatorMembership(tier_id=c.tier_id,creator_id=c.creator_id,member_id=c.subscriber_id)
    m.status='active' if c.status=='active' else c.status; m.current_period_end=c.current_period_end; m.payment_transaction_id=c.payment_transaction_id; db.session.add(m); return m

def create_charge(c, reason='renewal'):
    idem=f's48:{c.id}:{c.billing_cycle}:{reason}'
    existing=PaymentTransaction.query.filter_by(idempotency_key=idem).first()
    if existing: return existing
    tx=PaymentTransaction(user_id=c.subscriber_id,kind='creator_subscription',status='pending',amount_minor=c.amount_minor,currency=c.currency,provider='sandbox',provider_reference='S48-SUB-'+secrets.token_hex(10).upper(),idempotency_key=idem,description=f'Creator subscription {c.id} {reason}',metadata_json=json.dumps({'contract_id':c.id,'reason':reason,'tier_id':c.tier_id,'creator_id':c.creator_id}))
    db.session.add(tx); db.session.flush(); c.payment_transaction_id=tx.id; c.status='pending'; c.updated_at=now(); db.session.add(SubscriptionEvent(contract_id=c.id,event_type='charge_created',payment_transaction_id=tx.id,metadata_json=json.dumps({'reason':reason}))); db.session.commit(); return tx

@bp.get('/plans/<username>')
def plans(username):
    creator=User.query.filter_by(username=username.lower()).first_or_404(); rows=CreatorMembershipTier.query.filter_by(creator_id=creator.id,is_active=True).order_by(CreatorMembershipTier.price_minor.asc()).all()
    return jsonify(creator={'id':creator.id,'username':creator.username},items=[{'id':t.id,'name':t.name,'description':t.description,'price_minor':t.price_minor,'currency':t.currency,'benefits':json.loads(t.benefits_json or '[]')} for t in rows])

@bp.post('/subscribe/<int:tier_id>')
@login_required
def subscribe(tier_id):
    tier=CreatorMembershipTier.query.get_or_404(tier_id); creator=User.query.get_or_404(tier.creator_id)
    if creator.id==current_user.id: return jsonify(error='cannot_subscribe_to_self'),400
    if not tier.is_active: return jsonify(error='tier_inactive'),409
    offer=None; code=str((request.get_json(silent=True) or {}).get('offer_code','')).strip().upper()
    if code: offer=CreatorOffer.query.filter_by(creator_id=creator.id,code=code,is_active=True).first()
    c,created=create_contract(current_user.id,creator.id,tier,offer)
    if not created and c.status=='active': return jsonify(ok=True,already_subscribed=True,contract=contract_json(c))
    if offer:
        if offer.starts_at and offer.starts_at>now() or offer.ends_at and offer.ends_at<now() or (offer.max_redemptions and offer.redeemed_count>=offer.max_redemptions): return jsonify(error='offer_unavailable'),409
        offer.redeemed_count += 1
        db.session.add(CreatorOfferRedemption(offer_id=offer.id,subscriber_id=current_user.id,contract_id=c.id,discounted_minor=c.amount_minor))
    tx=create_charge(c,'initial')
    return jsonify(ok=True,contract=contract_json(c),payment={'id':tx.id,'status':tx.status,'provider':tx.provider,'provider_reference':tx.provider_reference}),201

@bp.post('/contracts/<int:contract_id>/change-tier')
@login_required
def change_tier(contract_id):
    c=CreatorSubscriptionContract.query.get_or_404(contract_id)
    if c.subscriber_id!=current_user.id: abort(403)
    data=request.get_json(silent=True) or {}; tier=tier_for(c.creator_id,int(data.get('tier_id',0) or 0))
    if not tier: return jsonify(error='invalid_tier'),400
    if c.tier_id==tier.id: return jsonify(ok=True,unchanged=True,contract=contract_json(c))
    old=c.tier; c.tier_id=tier.id; c.amount_minor=tier.price_minor; c.currency=tier.currency; c.updated_at=now()
    db.session.add(SubscriptionEvent(contract_id=c.id,event_type='tier_changed',metadata_json=json.dumps({'from_tier':old.id if old else None,'to_tier':tier.id}))); db.session.commit()
    return jsonify(ok=True,contract=contract_json(c),effective='next_billing_cycle')

@bp.post('/contracts/<int:contract_id>/cancel')
@login_required
def cancel(contract_id):
    c=CreatorSubscriptionContract.query.get_or_404(contract_id)
    if c.subscriber_id!=current_user.id: abort(403)
    c.cancel_at_period_end=True; c.auto_renew=False; db.session.add(SubscriptionEvent(contract_id=c.id,event_type='cancel_requested')); db.session.commit()
    return jsonify(ok=True,contract=contract_json(c))

@bp.post('/contracts/<int:contract_id>/resume')
@login_required
def resume(contract_id):
    c=CreatorSubscriptionContract.query.get_or_404(contract_id)
    if c.subscriber_id!=current_user.id: abort(403)
    if c.status not in ('active','past_due'): return jsonify(error='cannot_resume'),409
    c.cancel_at_period_end=False; c.auto_renew=True; db.session.add(SubscriptionEvent(contract_id=c.id,event_type='renewal_enabled')); db.session.commit(); return jsonify(ok=True,contract=contract_json(c))

@bp.get('/mine')
@login_required
def mine():
    rows=CreatorSubscriptionContract.query.filter_by(subscriber_id=current_user.id).order_by(CreatorSubscriptionContract.created_at.desc()).all()
    return jsonify(items=[contract_json(x) for x in rows])

@bp.get('/entitlement/post/<int:post_id>')
@login_required
def post_entitlement(post_id):
    x=CreatorExclusiveContent.query.filter_by(post_id=post_id,status='published').first()
    if not x: return jsonify(allowed=True,reason='not_restricted')
    allowed=entitlement(current_user.id,x.creator_id,x.tier_id if x.access_type=='tier' else None)
    return jsonify(allowed=allowed,reason='active_membership' if allowed else 'subscription_required',tier_id=x.tier_id,preview_text=x.preview_text)

@bp.post('/live/<int:broadcast_id>/subscriber-only')
@login_required
def set_live_subscriber_only(broadcast_id):
    from .models import LiveBroadcastSession
    b=LiveBroadcastSession.query.get_or_404(broadcast_id)
    if b.owner_id!=current_user.id: abort(403)
    enabled=bool((request.get_json(silent=True) or {}).get('enabled',True))
    row=LiveSubscriberOnly.query.filter_by(broadcast_id=b.id).first()
    if not row: row=LiveSubscriberOnly(broadcast_id=b.id,creator_id=b.owner_id,enabled=enabled); db.session.add(row)
    else: row.enabled=enabled
    db.session.commit(); return jsonify(ok=True,broadcast_id=b.id,subscriber_only=row.enabled)

@bp.get('/live/<int:broadcast_id>/entitlement')
@login_required
def live_entitlement(broadcast_id):
    from .models import LiveBroadcastSession
    b=LiveBroadcastSession.query.get_or_404(broadcast_id)
    restriction=LiveSubscriberOnly.query.filter_by(broadcast_id=b.id).first()
    restricted=bool(restriction and restriction.enabled)
    allowed=not restricted or entitlement(current_user.id,b.owner_id)
    return jsonify(allowed=allowed,subscriber_only=restricted,reason='subscriber_access' if allowed else 'subscriber_only')

@bp.post('/paid-content/<int:content_id>/purchase')
@login_required
def purchase_content(content_id):
    content=CreatorContent.query.get_or_404(content_id)
    if content.creator_id==current_user.id: return jsonify(error='own_content'),400
    if not content.is_paid: return jsonify(error='content_not_paid'),409
    existing=PaidContentPurchase.query.filter_by(content_id=content.id,buyer_id=current_user.id).filter(PaidContentPurchase.status.in_(['paid','refunded'])).first()
    if existing and existing.status=='paid': return jsonify(ok=True,already_unlocked=True,purchase_id=existing.id)
    idem=request.headers.get('Idempotency-Key','').strip() or secrets.token_urlsafe(18)
    if PaidContentPurchase.query.filter_by(idempotency_key=idem).first(): return jsonify(ok=True,duplicate=True)
    tx=PaymentTransaction(user_id=current_user.id,kind='creator_paid_content',status='pending',amount_minor=content.price_minor,currency=content.currency,provider='sandbox',provider_reference='S48-CONT-'+secrets.token_hex(9).upper(),idempotency_key='s48-content:'+idem,description=f'Paid creator content #{content.id}',metadata_json=json.dumps({'content_id':content.id,'creator_id':content.creator_id}))
    db.session.add(tx); db.session.flush(); p=PaidContentPurchase(content_id=content.id,buyer_id=current_user.id,creator_id=content.creator_id,amount_minor=content.price_minor,currency=content.currency,payment_transaction_id=tx.id,idempotency_key=idem,status='pending'); db.session.add(p); db.session.commit()
    return jsonify(ok=True,purchase_id=p.id,status='pending',payment_id=tx.id,provider='sandbox'),201

@bp.post('/paid-questions/<int:question_id>/refund')
@login_required
def refund_question(question_id):
    q=CreatorPaidQuestion.query.get_or_404(question_id)
    if q.asker_id!=current_user.id and current_user.role not in {'admin','moderator'}: abort(403)
    if q.status not in ('pending','paid'): return jsonify(error='not_refundable'),409
    tx=q.payment_transaction
    if not tx or tx.status!='succeeded': return jsonify(error='payment_not_settled'),409
    if PaymentRefund.query.filter_by(payment_transaction_id=tx.id).first(): return jsonify(error='refund_already_requested'),409
    r=PaymentRefund(payment_transaction_id=tx.id,amount_minor=tx.amount_minor,reason='Paid question refund requested',status='requested',provider_reference='S48-REF-'+secrets.token_hex(9).upper()); db.session.add(r); q.status='refunded'; db.session.add(SubscriptionEvent(event_type='paid_question_refund',metadata_json=json.dumps({'question_id':q.id,'refund_id':r.id}))); db.session.commit(); return jsonify(ok=True,refund_id=r.id,status=r.status),201

@bp.post('/reconcile')
@login_required
def reconcile():
    if current_user.role not in {'admin','moderator'}: abort(403)
    data=request.get_json(silent=True) or {}; provider=str(data.get('provider','sandbox')); start=now()-timedelta(days=int(data.get('days',1) or 1)); end=now()
    txs=PaymentTransaction.query.filter_by(provider=provider).filter(PaymentTransaction.status=='succeeded',PaymentTransaction.kind.in_(['creator_subscription','creator_paid_content','creator_tip'])).all()
    expected=sum(x.amount_minor for x in txs if start<=x.created_at<=end)
    rec=SubscriptionReconciliation(provider=provider,period_start=start,period_end=end,expected_minor=expected,provider_minor=int(data.get('provider_minor',expected) or 0),difference_minor=int(data.get('provider_minor',expected) or 0)-expected,status='matched' if int(data.get('provider_minor',expected) or 0)==expected else 'review')
    db.session.add(rec); db.session.commit(); return jsonify(id=rec.id,status=rec.status,expected_minor=rec.expected_minor,provider_minor=rec.provider_minor,difference_minor=rec.difference_minor)

@bp.post('/webhook/<provider>')
def webhook(provider):
    # Stage 48 provider-neutral event endpoint. Production providers must be verified by the provider adapter before settlement.
    raw=request.get_data(); secret=os.getenv('S48_WEBHOOK_SECRET','dev-stage48-webhook-secret').encode(); supplied=request.headers.get('X-SocialExtreme-Signature',''); expected=hmac.new(secret,raw,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied,expected): return jsonify(error='invalid_signature'),401
    payload=request.get_json(silent=True) or {}; event_id=str(payload.get('id','')).strip(); typ=str(payload.get('type','')).strip(); data=payload.get('data') or {}
    if not event_id or not typ: return jsonify(error='missing_event'),400
    if SubscriptionWebhookEvent.query.filter_by(provider=provider,event_id=event_id).first(): return jsonify(ok=True,duplicate=True)
    event=SubscriptionWebhookEvent(provider=provider,event_id=event_id,event_type=typ,payload_json=json.dumps(payload),status='received'); db.session.add(event); db.session.flush()
    ref=str(data.get('provider_reference','')); tx=PaymentTransaction.query.filter_by(provider_reference=ref).first()
    if not tx: event.status='ignored'; db.session.commit(); return jsonify(ok=True,status='ignored')
    contract_id=int((data.get('contract_id') or 0) or 0); c=db.session.get(CreatorSubscriptionContract,contract_id) if contract_id else None
    if typ=='payment.succeeded':
        tx.status='succeeded'
        if tx.kind=='creator_subscription' and c:
            c.status='active'; c.current_period_end=now()+timedelta(days=30); c.next_charge_at=c.current_period_end; c.billing_cycle+=1
            if c.cancel_at_period_end: c.auto_renew=False
            sync_legacy(c); sync_membership(c); issue_badge(c.creator_id,c.subscriber_id)
            fee=(tx.amount_minor*(c.creator.creator_profile.platform_fee_bps if c.creator.creator_profile else 1000)+9999)//10000
            ref2=f's48-sub:{c.id}:{tx.id}'
            if not CreatorEarning.query.filter_by(reference=ref2).first(): db.session.add(CreatorEarning(creator_id=c.creator_id,source_type='subscription',source_id=c.id,gross_minor=tx.amount_minor,platform_fee_minor=fee,net_minor=max(0,tx.amount_minor-fee),currency=tx.currency,status='settled',payment_transaction_id=tx.id,reference=ref2,settled_at=now()))
            db.session.add(Notification(user_id=c.subscriber_id,kind='subscription_active',message=f'Your subscription to @{c.creator.username} is active.'))
            db.session.add(Notification(user_id=c.creator_id,kind='creator_earning',message=f'New subscription payment received from @{c.subscriber.username}.'))
        elif tx.kind=='creator_paid_content':
            p=PaidContentPurchase.query.filter_by(payment_transaction_id=tx.id).first()
            if p: p.status='paid'; p.paid_at=now(); db.session.add(CreatorEarning(creator_id=p.creator_id,source_type='paid_content',source_id=p.id,gross_minor=tx.amount_minor,platform_fee_minor=(tx.amount_minor*1000+9999)//10000,net_minor=max(0,tx.amount_minor-((tx.amount_minor*1000+9999)//10000)),currency=tx.currency,status='settled',payment_transaction_id=tx.id,reference=f's48-content:{p.id}:{tx.id}',settled_at=now()))
        event.status='processed'
    elif typ=='payment.failed':
        tx.status='failed'
        if c: c.status='past_due'; db.session.add(SubscriptionEvent(contract_id=c.id,event_type='payment_failed',payment_transaction_id=tx.id))
        event.status='processed'
    elif typ=='payment.refunded':
        tx.status='refunded'
        p=PaidContentPurchase.query.filter_by(payment_transaction_id=tx.id).first()
        if p: p.status='refunded'
        for e in CreatorEarning.query.filter_by(payment_transaction_id=tx.id).all(): e.status='refunded'
        if c: c.status='cancelled'; sync_legacy(c); sync_membership(c)
        event.status='processed'
    else: event.status='ignored'
    event.processed_at=now(); db.session.commit(); return jsonify(ok=True,status=event.status)

# Mobile API
@bp.get('/api/plans/<username>')
@mobile_auth
def mobile_plans(username):
    creator=User.query.filter_by(username=username.lower()).first_or_404(); return plans_json(creator.id)

def plans_json(cid):
    rows=CreatorMembershipTier.query.filter_by(creator_id=cid,is_active=True).order_by(CreatorMembershipTier.price_minor.asc()).all()
    return jsonify(items=[{'id':t.id,'name':t.name,'description':t.description,'price_minor':t.price_minor,'currency':t.currency,'benefits':json.loads(t.benefits_json or '[]')} for t in rows])

@bp.post('/api/subscribe/<int:tier_id>')
@mobile_auth
def mobile_subscribe(tier_id):
    with app_request_user(request.mobile_user):
        tier=CreatorMembershipTier.query.get_or_404(tier_id); creator=User.query.get_or_404(tier.creator_id)
        if creator.id==request.mobile_user.id: return jsonify(error='cannot_subscribe_to_self'),400
        if not tier.is_active: return jsonify(error='tier_inactive'),409
        c,created=create_contract(request.mobile_user.id,creator.id,tier)
        if not created and c.status=='active': return jsonify(ok=True,already_subscribed=True,contract=contract_json(c))
        tx=create_charge(c,'initial'); return jsonify(ok=True,contract=contract_json(c),payment={'id':tx.id,'status':tx.status}),201

class app_request_user:
    def __init__(self,u): self.u=u
    def __enter__(self): return self
    def __exit__(self,*a): pass

@bp.get('/api/mine')
@mobile_auth
def mobile_mine():
    rows=CreatorSubscriptionContract.query.filter_by(subscriber_id=request.mobile_user.id).all(); return jsonify(items=[contract_json(x) for x in rows])

@bp.post('/api/contracts/<int:contract_id>/cancel')
@mobile_auth
def mobile_cancel(contract_id):
    c=CreatorSubscriptionContract.query.get_or_404(contract_id)
    if c.subscriber_id!=request.mobile_user.id: abort(403)
    c.cancel_at_period_end=True; c.auto_renew=False; db.session.add(SubscriptionEvent(contract_id=c.id,event_type='cancel_requested')); db.session.commit(); return jsonify(ok=True,contract=contract_json(c))

@bp.post('/api/contracts/<int:contract_id>/change-tier')
@mobile_auth
def mobile_change_tier(contract_id):
    c=CreatorSubscriptionContract.query.get_or_404(contract_id)
    if c.subscriber_id!=request.mobile_user.id: abort(403)
    data=request.get_json(silent=True) or {}; tier=tier_for(c.creator_id,int(data.get('tier_id',0) or 0))
    if not tier: return jsonify(error='invalid_tier'),400
    c.tier_id=tier.id; c.amount_minor=tier.price_minor; c.currency=tier.currency; db.session.add(SubscriptionEvent(contract_id=c.id,event_type='tier_changed',metadata_json=json.dumps({'to_tier':tier.id}))); db.session.commit(); return jsonify(ok=True,contract=contract_json(c),effective='next_billing_cycle')

class LiveSubscriberOnly(db.Model):
    __tablename__='live_subscriber_only'
    id=db.Column(db.Integer,primary_key=True)
    broadcast_id=db.Column(db.Integer,db.ForeignKey('live_broadcast_session.id'),unique=True,nullable=False,index=True)
    creator_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True)
    enabled=db.Column(db.Boolean,default=True,nullable=False)
    created_at=db.Column(db.DateTime,default=now)
    updated_at=db.Column(db.DateTime,default=now)

def process_expired_contracts(limit=100):
    rows=CreatorSubscriptionContract.query.filter(CreatorSubscriptionContract.status.in_(['active','past_due']),CreatorSubscriptionContract.current_period_end<now()).limit(limit).all()
    ids=[]
    for c in rows:
        c.status='cancelled' if c.cancel_at_period_end or not c.auto_renew else 'past_due'
        sync_legacy(c); sync_membership(c)
        if c.status=='cancelled':
            badge=CreatorSupporterBadge.query.filter_by(creator_id=c.creator_id,supporter_id=c.subscriber_id,badge_code='supporter').first()
            if badge: badge.active=False
        ids.append(c.id)
    db.session.commit()
    return ids

# A lightweight worker-safe renewal function. A real scheduler should call it from Celery.
def process_due_renewals(limit=100):
    rows=CreatorSubscriptionContract.query.filter(CreatorSubscriptionContract.status=='active',CreatorSubscriptionContract.auto_renew==True,CreatorSubscriptionContract.next_charge_at<=now()).limit(limit).all()
    ids=[]
    for c in rows:
        create_charge(c,'renewal'); ids.append(c.id)
    return ids

# Models are declared here to keep Stage 48 additive and migration-friendly.
class CreatorSubscriptionContract(db.Model):
    __tablename__='creator_subscription_contract'
    id=db.Column(db.Integer,primary_key=True); subscriber_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True); creator_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True); tier_id=db.Column(db.Integer,db.ForeignKey('creator_membership_tier.id'),nullable=False,index=True)
    amount_minor=db.Column(db.BigInteger,nullable=False); currency=db.Column(db.String(3),default='NGN',nullable=False); status=db.Column(db.String(30),default='pending',nullable=False,index=True); current_period_end=db.Column(db.DateTime); next_charge_at=db.Column(db.DateTime); auto_renew=db.Column(db.Boolean,default=True,nullable=False); cancel_at_period_end=db.Column(db.Boolean,default=False,nullable=False); billing_cycle=db.Column(db.Integer,default=0,nullable=False); payment_transaction_id=db.Column(db.Integer,db.ForeignKey('payment_transaction.id')); created_at=db.Column(db.DateTime,default=now); updated_at=db.Column(db.DateTime,default=now)
    subscriber=db.relationship('User',foreign_keys=[subscriber_id]); creator=db.relationship('User',foreign_keys=[creator_id]); tier=db.relationship('CreatorMembershipTier',foreign_keys=[tier_id]); payment_transaction=db.relationship('PaymentTransaction',foreign_keys=[payment_transaction_id])
    __table_args__=(db.UniqueConstraint('subscriber_id','creator_id',name='uq_s48_contract_pair'),)

class SubscriptionEvent(db.Model):
    __tablename__='creator_subscription_event'; id=db.Column(db.Integer,primary_key=True); contract_id=db.Column(db.Integer,db.ForeignKey('creator_subscription_contract.id'),index=True); event_type=db.Column(db.String(60),nullable=False,index=True); payment_transaction_id=db.Column(db.Integer,db.ForeignKey('payment_transaction.id')); metadata_json=db.Column(db.Text,default='{}'); created_at=db.Column(db.DateTime,default=now,index=True)

class PaidContentPurchase(db.Model):
    __tablename__='creator_paid_content_purchase'; id=db.Column(db.Integer,primary_key=True); content_id=db.Column(db.Integer,db.ForeignKey('creator_content.id'),nullable=False,index=True); buyer_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True); creator_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True); amount_minor=db.Column(db.BigInteger,nullable=False); currency=db.Column(db.String(3),default='NGN',nullable=False); status=db.Column(db.String(30),default='pending',nullable=False,index=True); payment_transaction_id=db.Column(db.Integer,db.ForeignKey('payment_transaction.id')); idempotency_key=db.Column(db.String(160),unique=True,nullable=False); paid_at=db.Column(db.DateTime); created_at=db.Column(db.DateTime,default=now)

class CreatorOfferRedemption(db.Model):
    __tablename__='creator_offer_redemption'; id=db.Column(db.Integer,primary_key=True); offer_id=db.Column(db.Integer,db.ForeignKey('creator_offer.id'),nullable=False,index=True); subscriber_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False,index=True); contract_id=db.Column(db.Integer,db.ForeignKey('creator_subscription_contract.id'),nullable=False,index=True); discounted_minor=db.Column(db.BigInteger,nullable=False); created_at=db.Column(db.DateTime,default=now); __table_args__=(db.UniqueConstraint('offer_id','subscriber_id',name='uq_s48_offer_subscriber'),)

class SubscriptionWebhookEvent(db.Model):
    __tablename__='creator_subscription_webhook'; id=db.Column(db.Integer,primary_key=True); provider=db.Column(db.String(50),nullable=False,index=True); event_id=db.Column(db.String(180),nullable=False); event_type=db.Column(db.String(100),nullable=False); payload_json=db.Column(db.Text,nullable=False); status=db.Column(db.String(30),default='received',nullable=False); processed_at=db.Column(db.DateTime); created_at=db.Column(db.DateTime,default=now); __table_args__=(db.UniqueConstraint('provider','event_id',name='uq_s48_webhook_event'),)

class SubscriptionReconciliation(db.Model):
    __tablename__='creator_subscription_reconciliation'; id=db.Column(db.Integer,primary_key=True); provider=db.Column(db.String(50),nullable=False,index=True); period_start=db.Column(db.DateTime,nullable=False); period_end=db.Column(db.DateTime,nullable=False); expected_minor=db.Column(db.BigInteger,default=0,nullable=False); provider_minor=db.Column(db.BigInteger,default=0,nullable=False); difference_minor=db.Column(db.BigInteger,default=0,nullable=False); status=db.Column(db.String(30),default='open',nullable=False); created_at=db.Column(db.DateTime,default=now)

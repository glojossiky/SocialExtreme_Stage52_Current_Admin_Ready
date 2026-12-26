import json, secrets
from datetime import timedelta
from flask import Blueprint, jsonify, request, abort
from flask_login import current_user, login_required
from . import db
from .models import (CreatorProfile, CreatorMembershipTier, CreatorMembership, CreatorExclusiveContent, CreatorOffer, CreatorStudioEvent, CreatorSubscription, CreatorEarning, CreatorPayout, CreatorPaidQuestion, Post, User, now)
from .mobile_api import mobile_auth

bp=Blueprint('creator_studio_pro',__name__,url_prefix='/creator-studio')

def profile(uid):
    p=CreatorProfile.query.filter_by(user_id=uid).first()
    if not p:
        p=CreatorProfile(user_id=uid); db.session.add(p); db.session.flush()
    return p

def dashboard(uid):
    earnings=CreatorEarning.query.filter_by(creator_id=uid).all()
    settled=sum(x.net_minor for x in earnings if x.status=='settled')
    pending=sum(x.net_minor for x in earnings if x.status!='settled')
    payouts=CreatorPayout.query.filter_by(creator_id=uid).all()
    requested=sum(x.amount_minor for x in payouts if x.status in ('requested','processing','pending'))
    completed=sum(x.amount_minor for x in payouts if x.status=='completed')
    subs=CreatorSubscription.query.filter_by(creator_id=uid,status='active').count()
    members=CreatorMembership.query.filter_by(creator_id=uid,status='active').count()
    return {'settled_minor':settled,'pending_minor':pending,'reserved_payout_minor':requested,'completed_payout_minor':completed,'active_subscribers':subs,'active_members':members,'currency':'NGN'}

@bp.get('/')
@login_required
def studio():
    p=profile(current_user.id)
    return jsonify(ok=True,profile={'title':p.display_title,'subscription_enabled':p.subscription_enabled,'monthly_price_minor':p.monthly_price_minor},dashboard=dashboard(current_user.id))

@bp.get('/tiers')
@login_required
def tiers():
    rows=CreatorMembershipTier.query.filter_by(creator_id=current_user.id).order_by(CreatorMembershipTier.price_minor.asc()).all()
    return jsonify(items=[{'id':x.id,'name':x.name,'description':x.description,'price_minor':x.price_minor,'currency':x.currency,'benefits':json.loads(x.benefits_json or '[]'),'active':x.is_active} for x in rows])

@bp.post('/tiers')
@login_required
def create_tier():
    data=request.get_json(silent=True) or {}; name=str(data.get('name','')).strip()[:100]; price=int(data.get('price_minor',0) or 0)
    if not name or price<0: return jsonify(error='invalid_tier'),400
    t=CreatorMembershipTier(creator_id=current_user.id,name=name,description=str(data.get('description',''))[:500],price_minor=price,benefits_json=json.dumps(data.get('benefits',[])[:12] if isinstance(data.get('benefits',[]),list) else []))
    db.session.add(t); db.session.commit(); return jsonify(id=t.id,status='active'),201

@bp.post('/tiers/<int:tier_id>/toggle')
@login_required
def toggle_tier(tier_id):
    t=CreatorMembershipTier.query.filter_by(id=tier_id,creator_id=current_user.id).first_or_404(); t.is_active=not t.is_active; db.session.commit(); return jsonify(id=t.id,active=t.is_active)

@bp.post('/exclusive-content')
@login_required
def exclusive_content():
    data=request.get_json(silent=True) or {}; post_id=int(data.get('post_id',0) or 0); post=Post.query.filter_by(id=post_id,user_id=current_user.id).first()
    if not post: return jsonify(error='post_not_owned'),404
    tier_id=data.get('tier_id'); tier=CreatorMembershipTier.query.filter_by(id=int(tier_id),creator_id=current_user.id,is_active=True).first() if tier_id else None
    row=CreatorExclusiveContent.query.filter_by(post_id=post.id).first() or CreatorExclusiveContent(creator_id=current_user.id,post_id=post.id)
    row.tier_id=tier.id if tier else None; row.access_type='tier' if tier else 'members'; row.preview_text=str(data.get('preview_text',''))[:500]; row.status='published'; db.session.add(row); db.session.commit(); return jsonify(id=row.id,status=row.status,access_type=row.access_type,tier_id=row.tier_id),201

@bp.get('/exclusive-content')
@login_required
def exclusive_list():
    rows=CreatorExclusiveContent.query.filter_by(creator_id=current_user.id).order_by(CreatorExclusiveContent.created_at.desc()).limit(100).all()
    return jsonify(items=[{'id':x.id,'post_id':x.post_id,'tier_id':x.tier_id,'access_type':x.access_type,'preview_text':x.preview_text,'status':x.status} for x in rows])

@bp.post('/offers')
@login_required
def offer():
    data=request.get_json(silent=True) or {}; code=str(data.get('code','')).strip().upper()[:40]; title=str(data.get('title','')).strip()[:160]
    if not code or not title: return jsonify(error='invalid_offer'),400
    if CreatorOffer.query.filter_by(creator_id=current_user.id,code=code).first(): return jsonify(error='offer_exists'),409
    o=CreatorOffer(creator_id=current_user.id,code=code,title=title,discount_bps=max(0,min(10000,int(data.get('discount_bps',0) or 0))),fixed_discount_minor=max(0,int(data.get('fixed_discount_minor',0) or 0)),max_redemptions=max(0,int(data.get('max_redemptions',0) or 0)),starts_at=now(),ends_at=now()+timedelta(days=max(1,min(365,int(data.get('duration_days',30) or 30))))); db.session.add(o); db.session.commit(); return jsonify(id=o.id,code=o.code,status='active'),201

@bp.get('/analytics')
@login_required
def analytics():
    events=CreatorStudioEvent.query.filter_by(creator_id=current_user.id).order_by(CreatorStudioEvent.created_at.desc()).limit(500).all()
    return jsonify(summary=dashboard(current_user.id),events=[{'event_type':e.event_type,'gross_minor':e.gross_minor,'net_minor':e.net_minor,'token_units':e.token_units,'created_at':e.created_at.isoformat()} for e in events])

@bp.post('/questions/<int:question_id>/answer')
@login_required
def answer_question(question_id):
    q=CreatorPaidQuestion.query.filter_by(id=question_id,creator_id=current_user.id).first_or_404()
    if q.status not in ('pending','paid'): return jsonify(error='question_not_answerable'),409
    answer=str((request.get_json(silent=True) or {}).get('answer','')).strip()[:5000]
    if not answer: return jsonify(error='answer_required'),400
    q.answer=answer; q.status='answered'; q.answered_at=now(); db.session.commit(); return jsonify(id=q.id,status=q.status)

# Mobile JSON API
@bp.get('/api/dashboard')
@mobile_auth
def mobile_dashboard(): return jsonify(ok=True,dashboard=dashboard(request.mobile_user.id),profile={'title':profile(request.mobile_user.id).display_title})

@bp.get('/api/tiers')
@mobile_auth
def mobile_tiers():
    rows=CreatorMembershipTier.query.filter_by(creator_id=request.mobile_user.id).all(); return jsonify(items=[{'id':x.id,'name':x.name,'price_minor':x.price_minor,'currency':x.currency,'benefits':json.loads(x.benefits_json or '[]'),'active':x.is_active} for x in rows])

@bp.post('/api/tiers')
@mobile_auth
def mobile_create_tier():
    data=request.get_json(silent=True) or {}; name=str(data.get('name','')).strip()[:100]; price=int(data.get('price_minor',0) or 0)
    if not name or price<0: return jsonify(error='invalid_tier'),400
    t=CreatorMembershipTier(creator_id=request.mobile_user.id,name=name,description=str(data.get('description',''))[:500],price_minor=price,benefits_json=json.dumps(data.get('benefits',[])[:12] if isinstance(data.get('benefits',[]),list) else [])); db.session.add(t); db.session.commit(); return jsonify(id=t.id),201

@bp.post('/api/offer')
@mobile_auth
def mobile_offer():
    data=request.get_json(silent=True) or {}; code=str(data.get('code','')).strip().upper()[:40]; title=str(data.get('title','')).strip()[:160]
    if not code or not title: return jsonify(error='invalid_offer'),400
    if CreatorOffer.query.filter_by(creator_id=request.mobile_user.id,code=code).first(): return jsonify(error='offer_exists'),409
    o=CreatorOffer(creator_id=request.mobile_user.id,code=code,title=title,discount_bps=max(0,min(10000,int(data.get('discount_bps',0) or 0))),max_redemptions=max(0,int(data.get('max_redemptions',0) or 0)),starts_at=now(),ends_at=now()+timedelta(days=30)); db.session.add(o); db.session.commit(); return jsonify(id=o.id,code=o.code),201

@bp.get('/api/analytics')
@mobile_auth
def mobile_analytics():
    return jsonify(summary=dashboard(request.mobile_user.id),content=CreatorExclusiveContent.query.filter_by(creator_id=request.mobile_user.id).count(),tiers=CreatorMembershipTier.query.filter_by(creator_id=request.mobile_user.id,is_active=True).count())

import json, hashlib, secrets
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, abort, jsonify, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from . import db
from .models import User, Post, now, AdCampaign, AdCreative, AdEvent, AdBillingTransaction, AdModerationReview, AdvertiserProfile

bp = Blueprint('advertising_stage49', __name__, url_prefix='/ads')

OBJECTIVES = {'awareness','traffic','engagement','conversion','app_install','lead_generation','sales'}
BID_MODELS = {'CPM','CPC','CPA'}
PLACEMENTS = {'feed','story','search','live','podcast','radio','marketplace','happening'}
STATUSES = {'draft','pending_review','active','paused','completed','rejected','exhausted'}


def staff():
    return current_user.is_authenticated and current_user.role in {'admin','moderator'}


def profile_for_user():
    return AdvertiserProfile.query.filter_by(owner_id=current_user.id).first()


def owns_campaign(c):
    p = profile_for_user()
    return bool(p and c.advertiser_id == p.id)


def audience(c):
    try:
        return json.loads(c.audience_json or '{}')
    except Exception:
        return {}


def age_from_user(user):
    # Stage 49 intentionally avoids inventing sensitive demographic data.
    return None


def target_matches(c, user, country='', region='', device='mobile', placement='feed'):
    a = audience(c)
    user = user or type('AnonymousUser', (), {'bio': ''})()
    countries = {str(x).upper() for x in a.get('countries', []) if x}
    regions = {str(x).upper() for x in a.get('regions', []) if x}
    devices = {str(x).lower() for x in a.get('devices', []) if x}
    placements = {str(x).lower() for x in a.get('placements', []) if x}
    if countries and str(country or '').upper() not in countries: return False
    if regions and str(region or '').upper() not in regions: return False
    if devices and str(device or '').lower() not in devices: return False
    if placements and str(placement or '').lower() not in placements: return False
    # Interest targeting is opt-in and only uses explicit profile signals when available.
    wanted = {str(x).strip().lower() for x in a.get('interests', []) if str(x).strip()}
    if wanted:
        user_interests = set()
        raw = getattr(user, 'bio', '') or ''
        user_interests.update(x.strip().lower() for x in raw.split(',') if x.strip())
        if not wanted.intersection(user_interests): return False
    age_min = a.get('age_min'); age_max = a.get('age_max')
    age = age_from_user(user)
    if age is not None:
        if age_min and age < int(age_min): return False
        if age_max and age > int(age_max): return False
    return True


def spend_today(campaign):
    day = now().replace(hour=0, minute=0, second=0, microsecond=0)
    return int(db.session.query(func.coalesce(func.sum(AdEvent.amount_minor), 0)).filter(
        AdEvent.campaign_id == campaign.id, AdEvent.created_at >= day,
        AdEvent.billable == True).scalar() or 0)


def total_spend(campaign):
    return int(db.session.query(func.coalesce(func.sum(AdEvent.amount_minor), 0)).filter(
        AdEvent.campaign_id == campaign.id, AdEvent.billable == True).scalar() or 0)


def budget_available(c):
    daily_ok = c.daily_budget_minor <= 0 or spend_today(c) < c.daily_budget_minor
    total_ok = c.total_budget_minor <= 0 or total_spend(c) < c.total_budget_minor
    return daily_ok and total_ok


def choose_creative(c):
    rows = AdCreative.query.filter_by(campaign_id=c.id, status='approved').all()
    if not rows: return None
    return rows[0]


def eligible_campaigns(country='', region='', device='mobile', placement='feed'):
    q = AdCampaign.query.filter(AdCampaign.status == 'active')
    rows = q.order_by(AdCampaign.updated_at.desc()).limit(100).all()
    out=[]
    current = now()
    for c in rows:
        if c.starts_at and c.starts_at > current: continue
        if c.ends_at and c.ends_at < current: continue
        if not budget_available(c): continue
        if not target_matches(c, current_user if current_user.is_authenticated else User.query.first(), country, region, device, placement): continue
        x = choose_creative(c)
        if x: out.append((c,x))
    return out


def record_event(c, x, typ, user_id=None, country='', region='', device='mobile', placement='feed', delivery_id=None):
    rates = {'CPM': ('impression', c.bid_minor), 'CPC': ('click', c.bid_minor), 'CPA': ('conversion', c.bid_minor)}
    amount = 0
    billable_type, rate = rates.get(c.bid_model, ('impression', c.bid_minor))
    if typ == billable_type:
        amount = max(0, int(rate or 0))
        if c.bid_model == 'CPM' and typ == 'impression': amount = max(0, int((rate + 999) // 1000))
    e = AdEvent(campaign_id=c.id, creative_id=x.id if x else None, user_id=user_id,
                event_type=typ, country_code=country, region_code=region,
                device_type=device, placement=placement, amount_minor=amount,
                billable=bool(amount), delivery_id=delivery_id)
    db.session.add(e)
    if amount: c.spent_minor = total_spend(c) + amount
    return e


@bp.route('/')
@login_required
def dashboard():
    p = profile_for_user(); campaigns=[]
    if p: campaigns=AdCampaign.query.filter_by(advertiser_id=p.id).order_by(AdCampaign.created_at.desc()).all()
    return render_template('ads_dashboard.html', profile=p, campaigns=campaigns)


@bp.route('/onboard', methods=['GET','POST'])
@login_required
def onboard():
    p=profile_for_user()
    if request.method=='POST':
        if not p:
            p=AdvertiserProfile(owner_id=current_user.id,
                business_name=request.form.get('business_name','').strip(),
                website_url=request.form.get('website_url','').strip(),
                country_code=request.form.get('country_code','NG').upper(),
                currency=request.form.get('currency','NGN').upper())
            if not p.business_name: flash('Business name is required.','error'); return redirect(url_for('advertising_stage49.onboard'))
            db.session.add(p); db.session.commit()
        return redirect(url_for('advertising_stage49.dashboard'))
    return render_template('ads_onboard.html', profile=p)


@bp.route('/campaign/new', methods=['GET','POST'])
@login_required
def new_campaign():
    p=profile_for_user()
    if not p: return redirect(url_for('advertising_stage49.onboard'))
    if request.method=='POST':
        try:
            daily=max(0,int(request.form.get('daily_budget_minor','0') or 0)); total=max(0,int(request.form.get('total_budget_minor','0') or 0)); bid=max(0,int(request.form.get('bid_minor','0') or 0))
        except ValueError: abort(400)
        countries=[x.strip().upper() for x in request.form.get('countries','').split(',') if x.strip()]
        regions=[x.strip().upper() for x in request.form.get('regions','').split(',') if x.strip()]
        devices=[x.strip().lower() for x in request.form.get('devices','').split(',') if x.strip()]
        placements=[x.strip().lower() for x in request.form.get('placements','feed').split(',') if x.strip()]
        interests=[x.strip().lower() for x in request.form.get('interests','').split(',') if x.strip()]
        objective=request.form.get('objective','awareness'); bid_model=request.form.get('bid_model','CPM')
        if objective not in OBJECTIVES or bid_model not in BID_MODELS or not placements or not set(placements).issubset(PLACEMENTS): abort(400)
        a={'countries':countries,'regions':regions,'devices':devices,'placements':placements,'interests':interests,'age_min':request.form.get('age_min',''),'age_max':request.form.get('age_max','')}
        c=AdCampaign(advertiser_id=p.id,name=request.form.get('name','').strip(),objective=objective,bid_model=bid_model,bid_minor=bid,
            daily_budget_minor=daily,total_budget_minor=total,currency=p.currency,region_code=(regions[0] if regions else p.country_code),audience_json=json.dumps(a),
            starts_at=now(), status='draft')
        if not c.name: flash('Campaign name is required.','error'); return redirect(url_for('advertising_stage49.new_campaign'))
        db.session.add(c); db.session.commit(); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))
    return render_template('ads_campaign_form.html', profile=p, placements=sorted(PLACEMENTS), objectives=sorted(OBJECTIVES), bid_models=sorted(BID_MODELS))


@bp.route('/campaign/<int:campaign_id>')
@login_required
def campaign(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not (owns_campaign(c) or staff()): abort(404)
    events=AdEvent.query.filter_by(campaign_id=c.id).order_by(AdEvent.created_at.desc()).limit(100).all()
    creatives=AdCreative.query.filter_by(campaign_id=c.id).all()
    stats={k:AdEvent.query.filter_by(campaign_id=c.id,event_type=k).count() for k in ('impression','click','conversion')}
    stats['spend_minor']=total_spend(c); stats['daily_spend_minor']=spend_today(c)
    return render_template('ads_campaign_detail.html',campaign=c,creatives=creatives,events=events,stats=stats,audience=audience(c))


@bp.route('/campaign/<int:campaign_id>/creative', methods=['POST'])
@login_required
def creative(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    x=AdCreative(campaign_id=c.id,headline=request.form.get('headline','').strip(),body=request.form.get('body',''),media_url=request.form.get('media_url',''),destination_url=request.form.get('destination_url',''),call_to_action=request.form.get('call_to_action','Learn More'),status='pending_review')
    if not x.headline: flash('Headline is required.','error'); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))
    db.session.add(x); db.session.flush(); db.session.add(AdModerationReview(creative_id=x.id)); db.session.commit(); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))


@bp.route('/campaign/<int:campaign_id>/status/<action>', methods=['POST'])
@login_required
def campaign_status(campaign_id,action):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    if action not in {'pause','resume','submit'}: abort(400)
    if action=='resume' and not budget_available(c): flash('Campaign budget is exhausted.','error'); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))
    c.status={'pause':'paused','resume':'active','submit':'pending_review'}[action]
    db.session.commit(); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))


@bp.route('/api/serve')
def serve():
    country=request.args.get('country','').upper(); region=request.args.get('region','').upper(); device=request.args.get('device','mobile').lower(); placement=request.args.get('placement','feed').lower()
    rows=eligible_campaigns(country,region,device,placement)
    if not rows: return jsonify({'ad':None})
    c,x=rows[0]
    raw=secrets.token_urlsafe(32); token=hashlib.sha256(raw.encode()).hexdigest()
    d=AdDelivery(campaign_id=c.id,creative_id=x.id,user_id=current_user.id if current_user.is_authenticated else None,placement=placement,token_hash=token,expires_at=now()+timedelta(minutes=15))
    db.session.add(d); db.session.commit()
    return jsonify({'ad':{'delivery_token':raw,'campaign_id':c.id,'creative_id':x.id,'headline':x.headline,'body':x.body,'media_url':x.media_url,'destination_url':x.destination_url,'call_to_action':x.call_to_action,'placement':placement}})


@bp.route('/api/event', methods=['POST'])
def event():
    data=request.get_json(silent=True) or {}; raw=str(data.get('delivery_token','')); typ=str(data.get('event_type','impression'))
    if not raw or typ not in {'impression','click','conversion'}: abort(400)
    token=hashlib.sha256(raw.encode()).hexdigest(); d=AdDelivery.query.filter_by(token_hash=token).first()
    if not d or d.expires_at < now(): abort(400)
    if d.used and typ=='impression': return jsonify(ok=True,duplicate=True)
    c=db.session.get(AdCampaign,d.campaign_id); x=db.session.get(AdCreative,d.creative_id)
    if not c or not x or c.status!='active': abort(400)
    if not budget_available(c) and typ!='conversion': return jsonify(ok=False,error='budget_exhausted'),409
    if typ=='impression': d.used=True
    e=record_event(c,x,typ,current_user.id if current_user.is_authenticated else d.user_id, str(data.get('country_code','')),str(data.get('region_code','')),str(data.get('device_type','mobile')),d.placement,d.id)
    db.session.commit(); return jsonify(ok=True,event_id=e.id,charge_minor=e.amount_minor)


@bp.route('/billing/<int:campaign_id>', methods=['POST'])
@login_required
def billing(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    amount=max(0,int(request.form.get('amount_minor','0') or 0)); key=request.form.get('idempotency_key') or secrets.token_urlsafe(18)
    if amount<=0: abort(400)
    if AdBillingTransaction.query.filter_by(idempotency_key=key).first(): return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))
    tx=AdBillingTransaction(advertiser_id=c.advertiser_id,campaign_id=c.id,amount_minor=amount,currency=c.currency,transaction_type='campaign_funding',idempotency_key=key,status='pending')
    db.session.add(tx); db.session.commit(); flash('Funding intent created. A verified payment provider must settle it before advertising spend becomes real.','info'); return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))


@bp.route('/moderation')
@login_required
def moderation():
    if not staff(): abort(403)
    reviews=AdModerationReview.query.filter_by(decision='pending').order_by(AdModerationReview.created_at.asc()).all()
    return render_template('ads_moderation.html',reviews=reviews)


@bp.route('/moderation/<int:review_id>/<decision>', methods=['POST'])
@login_required
def moderation_decision(review_id,decision):
    if not staff() or decision not in {'approved','rejected'}: abort(403)
    r=db.session.get(AdModerationReview,review_id)
    if not r: abort(404)
    r.decision=decision; r.reviewer_id=current_user.id; r.reason=request.form.get('reason','')
    creative=db.session.get(AdCreative,r.creative_id)
    if creative: creative.status=decision
    if creative and decision=='approved': creative.campaign.status='pending_review'
    db.session.commit(); return redirect(url_for('advertising_stage49.moderation'))


@bp.route('/moderation/campaign/<int:campaign_id>/approve', methods=['POST'])
@login_required
def approve_campaign(campaign_id):
    if not staff(): abort(403)
    c=db.session.get(AdCampaign,campaign_id)
    if not c: abort(404)
    if not c.creatives or not any(x.status=='approved' for x in c.creatives): flash('Approve at least one creative first.','error')
    else: c.status='active'; db.session.commit(); flash('Campaign activated.','success')
    return redirect(url_for('advertising_stage49.campaign',campaign_id=c.id))


@bp.route('/api/analytics/<int:campaign_id>')
@login_required
def analytics(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not (owns_campaign(c) or staff()): abort(404)
    rows=db.session.query(AdEvent.event_type,func.count(AdEvent.id),func.coalesce(func.sum(AdEvent.amount_minor),0)).filter_by(campaign_id=c.id).group_by(AdEvent.event_type).all()
    return jsonify(campaign_id=c.id, status=c.status, daily_spend_minor=spend_today(c), total_spend_minor=total_spend(c), events=[{'type':t,'count':int(n),'amount_minor':int(a)} for t,n,a in rows])


@bp.route('/api/reconcile/<int:campaign_id>', methods=['POST'])
@login_required
def reconcile(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not (owns_campaign(c) or staff()): abort(404)
    event_spend=total_spend(c); provider_funded=sum((x.amount_minor for x in AdBillingTransaction.query.filter_by(campaign_id=c.id,status='settled').all()),0)
    r=AdReconciliation(campaign_id=c.id,provider='internal_pending',period_start=now()-timedelta(days=30),period_end=now(),billable_minor=event_spend,funded_minor=provider_funded,difference_minor=provider_funded-event_spend,status='matched' if provider_funded>=event_spend else 'underfunded')
    db.session.add(r); db.session.commit(); return jsonify(ok=True,reconciliation_id=r.id,status=r.status,difference_minor=r.difference_minor)

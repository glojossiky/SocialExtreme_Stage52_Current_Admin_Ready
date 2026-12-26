import json, secrets
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, abort, jsonify, flash
from flask_login import login_required, current_user
from . import db
from .models import AdvertiserProfile, AdCampaign, AdCreative, AdEvent, AdBillingTransaction, AdModerationReview, User

bp=Blueprint('advertising', __name__, url_prefix='/business')

def profile_for_user():
    return AdvertiserProfile.query.filter_by(owner_id=current_user.id).first()

def staff():
    return current_user.is_authenticated and current_user.role in {'admin','moderator'}

def owns_campaign(c):
    p=profile_for_user(); return p and c.advertiser_id==p.id

@bp.route('/')
@login_required
def dashboard():
    p=profile_for_user(); campaigns=[]
    if p: campaigns=AdCampaign.query.filter_by(advertiser_id=p.id).order_by(AdCampaign.created_at.desc()).all()
    return render_template('business_dashboard.html', profile=p, campaigns=campaigns)

@bp.route('/onboard', methods=['GET','POST'])
@login_required
def onboard():
    p=profile_for_user()
    if request.method=='POST':
        if not p:
            p=AdvertiserProfile(owner_id=current_user.id, business_name=request.form.get('business_name','').strip(), website_url=request.form.get('website_url','').strip(), country_code=request.form.get('country_code','NG').upper(), currency=request.form.get('currency','NGN').upper())
            if not p.business_name: flash('Business name is required.','error'); return redirect(url_for('advertising.onboard'))
            db.session.add(p); db.session.commit()
        return redirect(url_for('advertising.dashboard'))
    return render_template('business_onboard.html', profile=p)

@bp.route('/campaign/new', methods=['GET','POST'])
@login_required
def new_campaign():
    p=profile_for_user()
    if not p: return redirect(url_for('advertising.onboard'))
    if request.method=='POST':
        daily=max(0,int(request.form.get('daily_budget_minor','0') or 0)); total=max(0,int(request.form.get('total_budget_minor','0') or 0))
        c=AdCampaign(advertiser_id=p.id,name=request.form.get('name','').strip(),objective=request.form.get('objective','awareness'),daily_budget_minor=daily,total_budget_minor=total,currency=p.currency,region_code=request.form.get('region_code',p.country_code),audience_json=json.dumps({'age_min':request.form.get('age_min',''),'age_max':request.form.get('age_max',''),'interests':request.form.get('interests','')}))
        if not c.name: flash('Campaign name is required.','error'); return redirect(url_for('advertising.new_campaign'))
        db.session.add(c); db.session.commit(); return redirect(url_for('advertising.campaign', campaign_id=c.id))
    return render_template('campaign_form.html', profile=p)

@bp.route('/campaign/<int:campaign_id>')
@login_required
def campaign(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not (owns_campaign(c) or staff()): abort(404)
    events=AdEvent.query.filter_by(campaign_id=c.id).order_by(AdEvent.created_at.desc()).limit(100).all()
    creatives=AdCreative.query.filter_by(campaign_id=c.id).all()
    stats={k:AdEvent.query.filter_by(campaign_id=c.id,event_type=k).count() for k in ('impression','click','conversion')}
    return render_template('campaign_detail.html', campaign=c, creatives=creatives, events=events, stats=stats)

@bp.route('/campaign/<int:campaign_id>/creative', methods=['POST'])
@login_required
def creative(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    x=AdCreative(campaign_id=c.id,headline=request.form.get('headline','').strip(),body=request.form.get('body',''),media_url=request.form.get('media_url',''),destination_url=request.form.get('destination_url',''),call_to_action=request.form.get('call_to_action','Learn More'))
    if not x.headline: flash('Headline is required.','error'); return redirect(url_for('advertising.campaign',campaign_id=c.id))
    db.session.add(x); db.session.commit(); return redirect(url_for('advertising.campaign',campaign_id=c.id))

@bp.route('/campaign/<int:campaign_id>/status/<action>', methods=['POST'])
@login_required
def campaign_status(campaign_id,action):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    if action not in {'pause','resume','submit'}: abort(400)
    c.status={'pause':'paused','resume':'active','submit':'pending_review'}[action]; db.session.commit(); return redirect(url_for('advertising.campaign',campaign_id=c.id))

@bp.route('/api/event', methods=['POST'])
@login_required
def event():
    data=request.get_json(silent=True) or {}
    c=db.session.get(AdCampaign,int(data.get('campaign_id',0) or 0)); x=db.session.get(AdCreative,int(data.get('creative_id',0) or 0)) if data.get('creative_id') else None
    if not c or c.status!='active' or (x and x.campaign_id!=c.id): abort(400)
    typ=str(data.get('event_type','impression'))
    if typ not in {'impression','click','conversion'}: abort(400)
    e=AdEvent(campaign_id=c.id,creative_id=x.id if x else None,user_id=current_user.id,event_type=typ,country_code=str(data.get('country_code','')),region_code=str(data.get('region_code','')),device_type=str(data.get('device_type','mobile')))
    db.session.add(e); db.session.commit(); return jsonify(ok=True,event_id=e.id)

@bp.route('/billing/<int:campaign_id>', methods=['POST'])
@login_required
def billing(campaign_id):
    c=db.session.get(AdCampaign,campaign_id)
    if not c or not owns_campaign(c): abort(403)
    amount=max(0,int(request.form.get('amount_minor','0') or 0)); key=request.form.get('idempotency_key') or secrets.token_urlsafe(18)
    if AdBillingTransaction.query.filter_by(idempotency_key=key).first(): return redirect(url_for('advertising.campaign',campaign_id=c.id))
    tx=AdBillingTransaction(advertiser_id=c.advertiser_id,campaign_id=c.id,amount_minor=amount,currency=c.currency,transaction_type='campaign_funding',idempotency_key=key)
    db.session.add(tx); db.session.commit(); flash('Funding transaction created in pending state. Connect a verified payment provider before live billing.','info'); return redirect(url_for('advertising.campaign',campaign_id=c.id))

@bp.route('/moderation')
@login_required
def moderation():
    if not staff(): abort(403)
    reviews=AdModerationReview.query.filter_by(decision='pending').order_by(AdModerationReview.created_at.asc()).all()
    return render_template('ad_moderation.html',reviews=reviews)

@bp.route('/moderation/<int:review_id>/<decision>', methods=['POST'])
@login_required
def moderation_decision(review_id,decision):
    if not staff() or decision not in {'approved','rejected'}: abort(403)
    r=db.session.get(AdModerationReview,review_id)
    if not r: abort(404)
    r.decision=decision; r.reviewer_id=current_user.id; r.reason=request.form.get('reason','')
    creative=db.session.get(AdCreative,r.creative_id)
    if creative: creative.status=decision
    db.session.commit(); return redirect(url_for('advertising.moderation'))

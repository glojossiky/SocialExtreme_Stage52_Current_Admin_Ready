from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc, func
from . import db
from .models import User, Follow, CreatorIdentity, VerificationRequest, UserVerification, ReputationEvent, CreatorProfile, Post, now

bp=Blueprint('identity',__name__,url_prefix='/identity')

def identity_for(uid):
    row=CreatorIdentity.query.filter_by(user_id=uid).first()
    if not row:
        row=CreatorIdentity(user_id=uid); db.session.add(row); db.session.flush()
    return row

def reputation(uid):
    points=db.session.query(func.coalesce(func.sum(ReputationEvent.points),0)).filter_by(user_id=uid).scalar() or 0
    followers=Follow.query.filter_by(following_id=uid).count()
    posts=Post.query.filter_by(user_id=uid).count()
    verification=UserVerification.query.filter_by(user_id=uid,status='verified').first()
    # Transparent, bounded reputation for product UX; not a moderation or financial score.
    return int(points + min(followers,500) + min(posts*2,200) + (100 if verification else 0))

@bp.get('/me')
@login_required
def me():
    ident=identity_for(current_user.id)
    cp=CreatorProfile.query.filter_by(user_id=current_user.id).first()
    verification=UserVerification.query.filter_by(user_id=current_user.id).first()
    pending=VerificationRequest.query.filter_by(user_id=current_user.id,status='pending').order_by(desc(VerificationRequest.created_at)).first()
    return render_template('identity.html',user=current_user,identity=ident,creator=cp,verification=verification,pending=pending,reputation=reputation(current_user.id))

@bp.post('/profile')
@login_required
def profile():
    ident=identity_for(current_user.id)
    ident.headline=request.form.get('headline','').strip()[:180]
    ident.category=request.form.get('category','General').strip()[:80] or 'General'
    ident.website_url=request.form.get('website_url','').strip()[:1000]
    ident.country=request.form.get('country','').strip()[:100]
    ident.city=request.form.get('city','').strip()[:100]
    ident.public_email=request.form.get('public_email','').strip()[:255]
    ident.is_professional=request.form.get('is_professional')=='on'
    db.session.add(ReputationEvent(user_id=current_user.id,event_type='profile_completed',points=10))
    db.session.commit(); flash('Professional identity updated.','success'); return redirect(url_for('identity.me'))

@bp.post('/verification')
@login_required
def request_verification():
    existing=VerificationRequest.query.filter_by(user_id=current_user.id,status='pending').first()
    if existing: flash('You already have a verification request under review.','error'); return redirect(url_for('identity.me'))
    req=VerificationRequest(user_id=current_user.id,request_type=request.form.get('request_type','creator')[:30],legal_name=request.form.get('legal_name','').strip()[:180],organisation_name=request.form.get('organisation_name','').strip()[:180],website_url=request.form.get('website_url','').strip()[:1000],evidence_url=request.form.get('evidence_url','').strip()[:1000],note=request.form.get('note','').strip()[:3000])
    db.session.add(req); db.session.commit(); flash('Verification request submitted for review.','success'); return redirect(url_for('identity.me'))

@bp.get('/<username>')
def public(username):
    user=User.query.filter_by(username=username).first_or_404(); ident=identity_for(user.id); verification=UserVerification.query.filter_by(user_id=user.id,status='verified').first(); cp=CreatorProfile.query.filter_by(user_id=user.id).first(); posts=Post.query.filter_by(user_id=user.id,visibility='public').order_by(desc(Post.created_at)).limit(12).all()
    followers=Follow.query.filter_by(following_id=user.id).count(); following=Follow.query.filter_by(follower_id=user.id).count()
    return render_template('identity_public.html',user=user,identity=ident,verification=verification,creator=cp,posts=posts,followers=followers,following=following,reputation=reputation(user.id))

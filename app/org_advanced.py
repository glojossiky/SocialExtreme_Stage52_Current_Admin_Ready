from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import OrganisationalHub, OrganisationalHubMember, OrganisationalPost, OrganisationalAnnouncement, HubVerification, OrganisationInvite, User, Notification, AuditLog, now

bp=Blueprint('org_advanced',__name__,url_prefix='/hub-space')
def membership(hid): return OrganisationalHubMember.query.filter_by(hub_id=hid,user_id=current_user.id).first()
def manager(m): return m and m.role in ('owner','admin')

@bp.get('/<slug>')
@login_required
def space(slug):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    posts=OrganisationalPost.query.filter_by(hub_id=h.id).order_by(desc(OrganisationalPost.created_at)).limit(50).all()
    announcements=OrganisationalAnnouncement.query.filter_by(hub_id=h.id).order_by(desc(OrganisationalAnnouncement.created_at)).limit(10).all()
    members=OrganisationalHubMember.query.filter_by(hub_id=h.id).order_by(desc(OrganisationalHubMember.created_at)).limit(100).all()
    verification=HubVerification.query.filter_by(hub_id=h.id).first()
    invites=OrganisationInvite.query.filter_by(hub_id=h.id,status='pending').order_by(desc(OrganisationInvite.created_at)).limit(20).all() if manager(m) else []
    return render_template('hub_space.html',hub=h,membership=m,posts=posts,announcements=announcements,members=members,verification=verification,invites=invites)

@bp.post('/<slug>/post')
@login_required
def post(slug):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    if not m: flash('Join the Organisational Hub before posting.','error'); return redirect(url_for('org_advanced.space',slug=h.slug))
    body=request.form.get('body','').strip()
    if body and len(body)<=5000:
        db.session.add(OrganisationalPost(hub_id=h.id,author_id=current_user.id,body=body)); db.session.commit(); flash('Organisation post published.','success')
    return redirect(url_for('org_advanced.space',slug=h.slug))

@bp.post('/<slug>/announcement')
@login_required
def announcement(slug):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    if not manager(m): abort(403)
    title=request.form.get('title','').strip(); body=request.form.get('body','').strip()
    if title and body:
        db.session.add(OrganisationalAnnouncement(hub_id=h.id,author_id=current_user.id,title=title[:180],body=body[:5000])); db.session.commit(); flash('Organisation announcement published.','success')
    return redirect(url_for('org_advanced.space',slug=h.slug))

@bp.post('/<slug>/verification')
@login_required
def verification(slug):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    if not manager(m): abort(403)
    v=HubVerification.query.filter_by(hub_id=h.id).first()
    if not v:
        v=HubVerification(hub_id=h.id,submitted_by=current_user.id,status='pending',note=request.form.get('note','')[:1000]); db.session.add(v)
    else: v.status='pending'; v.note=request.form.get('note','')[:1000]; v.submitted_by=current_user.id; v.reviewed_by=None; v.reviewed_at=None
    db.session.commit(); flash('Verification request submitted.','success'); return redirect(url_for('org_advanced.space',slug=h.slug))

@bp.post('/<slug>/member/<int:uid>/role')
@login_required
def role(slug,uid):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    if not m or m.role!='owner': abort(403)
    target=OrganisationalHubMember.query.filter_by(hub_id=h.id,user_id=uid).first_or_404(); role=request.form.get('role','staff')
    if uid==current_user.id or role not in ('staff','admin'): return redirect(url_for('org_advanced.space',slug=h.slug))
    target.role=role; db.session.add(AuditLog(actor_id=current_user.id,action='hub_member_role_changed',target_type='hub_member',target_id=target.id,details=role)); db.session.commit()
    return redirect(url_for('org_advanced.space',slug=h.slug))

@bp.post('/<slug>/invite')
@login_required
def invite(slug):
    h=OrganisationalHub.query.filter_by(slug=slug).first_or_404(); m=membership(h.id)
    if not manager(m): abort(403)
    username=request.form.get('username','').strip(); u=User.query.filter_by(username=username).first()
    if not u or u.id==current_user.id: flash('User not found.','error'); return redirect(url_for('org_advanced.space',slug=h.slug))
    if OrganisationalHubMember.query.filter_by(hub_id=h.id,user_id=u.id).first(): flash('User is already a member.','error'); return redirect(url_for('org_advanced.space',slug=h.slug))
    existing=OrganisationInvite.query.filter_by(hub_id=h.id,invitee_id=u.id,status='pending').first()
    if not existing: db.session.add(OrganisationInvite(hub_id=h.id,inviter_id=current_user.id,invitee_id=u.id,role='staff')); db.session.commit(); flash('Invitation created.','success')
    return redirect(url_for('org_advanced.space',slug=h.slug))

@bp.post('/invite/<int:invite_id>/<action>')
@login_required
def respond(invite_id,action):
    inv=OrganisationInvite.query.filter_by(id=invite_id,invitee_id=current_user.id,status='pending').first_or_404()
    if action=='accept':
        if not OrganisationalHubMember.query.filter_by(hub_id=inv.hub_id,user_id=current_user.id).first(): db.session.add(OrganisationalHubMember(hub_id=inv.hub_id,user_id=current_user.id,role=inv.role))
        inv.status='accepted'
    elif action=='decline': inv.status='declined'
    else: abort(400)
    inv.responded_at=now(); db.session.commit(); return redirect(url_for('org.index'))

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import Community, CommunityMember, CommunityPost, CommunityAnnouncement, Notification, AuditLog, now

bp=Blueprint('community_advanced',__name__,url_prefix='/community-space')

def member(cid): return CommunityMember.query.filter_by(community_id=cid,user_id=current_user.id).first()
def manager(m): return m and m.role in ('owner','moderator')

@bp.get('/<int:cid>')
@login_required
def space(cid):
    c=db.session.get(Community,cid) or abort(404); m=member(cid)
    posts=CommunityPost.query.filter_by(community_id=cid).order_by(desc(CommunityPost.created_at)).limit(50).all()
    announcements=CommunityAnnouncement.query.filter_by(community_id=cid).order_by(desc(CommunityAnnouncement.created_at)).limit(10).all()
    members=CommunityMember.query.filter_by(community_id=cid).order_by(desc(CommunityMember.created_at)).limit(100).all()
    return render_template('community_space.html',community=c,membership=m,posts=posts,announcements=announcements,members=members)

@bp.post('/<int:cid>/post')
@login_required
def post(cid):
    m=member(cid)
    if not m: flash('Join the community before posting.','error'); return redirect(url_for('community_advanced.space',cid=cid))
    body=request.form.get('body','').strip()
    if not body or len(body)>5000: flash('Enter a post up to 5,000 characters.','error')
    else:
        db.session.add(CommunityPost(community_id=cid,author_id=current_user.id,body=body)); db.session.commit(); flash('Community post published.','success')
    return redirect(url_for('community_advanced.space',cid=cid))

@bp.post('/<int:cid>/announcement')
@login_required
def announcement(cid):
    m=member(cid)
    if not manager(m): abort(403)
    title=request.form.get('title','').strip(); body=request.form.get('body','').strip()
    if title and body:
        db.session.add(CommunityAnnouncement(community_id=cid,author_id=current_user.id,title=title[:180],body=body[:5000])); db.session.commit()
        flash('Announcement published.','success')
    return redirect(url_for('community_advanced.space',cid=cid))

@bp.post('/<int:cid>/member/<int:uid>/role')
@login_required
def role(cid,uid):
    m=member(cid)
    if not m or m.role!='owner': abort(403)
    target=CommunityMember.query.filter_by(community_id=cid,user_id=uid).first_or_404(); role=request.form.get('role','member')
    if uid==current_user.id or role not in ('member','moderator'): return redirect(url_for('community_advanced.space',cid=cid))
    target.role=role; db.session.add(AuditLog(actor_id=current_user.id,action='community_member_role_changed',target_type='community_member',target_id=target.id,details=role)); db.session.commit()
    return redirect(url_for('community_advanced.space',cid=cid))

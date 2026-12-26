from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import Community, CommunityMember, User, Post, now

bp=Blueprint('community', __name__, url_prefix='/communities')

@bp.get('/')
@login_required
def index():
    communities=Community.query.order_by(desc(Community.created_at)).limit(50).all()
    return render_template('communities.html', communities=communities)

@bp.post('/create')
@login_required
def create():
    name=request.form.get('name','').strip(); description=request.form.get('description','').strip()
    if not name or len(name)>120:
        flash('Enter a valid community name.','error'); return redirect(url_for('community.index'))
    if Community.query.filter_by(name=name).first():
        flash('That community name already exists.','error'); return redirect(url_for('community.index'))
    c=Community(name=name[:120], description=description[:3000], owner_id=current_user.id)
    db.session.add(c); db.session.flush()
    db.session.add(CommunityMember(community_id=c.id,user_id=current_user.id,role='owner'))
    db.session.commit(); return redirect(url_for('community.detail', community_id=c.id))

@bp.get('/<int:community_id>')
@login_required
def detail(community_id):
    c=db.session.get(Community,community_id) or abort(404)
    membership=CommunityMember.query.filter_by(community_id=c.id,user_id=current_user.id).first()
    members=CommunityMember.query.filter_by(community_id=c.id).order_by(desc(CommunityMember.created_at)).limit(30).all()
    return render_template('community_detail.html', community=c, membership=membership, members=members)

@bp.post('/<int:community_id>/join')
@login_required
def join(community_id):
    c=db.session.get(Community,community_id) or abort(404)
    if not CommunityMember.query.filter_by(community_id=c.id,user_id=current_user.id).first():
        db.session.add(CommunityMember(community_id=c.id,user_id=current_user.id,role='member')); db.session.commit()
    return redirect(url_for('community.detail', community_id=c.id))

@bp.post('/<int:community_id>/leave')
@login_required
def leave(community_id):
    c=db.session.get(Community,community_id) or abort(404)
    m=CommunityMember.query.filter_by(community_id=c.id,user_id=current_user.id).first()
    if m and m.role!='owner': db.session.delete(m); db.session.commit()
    return redirect(url_for('community.detail', community_id=c.id))

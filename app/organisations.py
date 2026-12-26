from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import OrganisationalHub, OrganisationalHubMember
import re

bp=Blueprint('org', __name__, url_prefix='/organisational-hubs')

def slugify(value):
    value=re.sub(r'[^a-zA-Z0-9]+','-',value.lower()).strip('-')
    return value[:170] or 'organisation'

@bp.get('/')
@login_required
def index():
    hubs=OrganisationalHub.query.order_by(desc(OrganisationalHub.created_at)).limit(50).all()
    return render_template('hubs.html', hubs=hubs)

@bp.post('/create')
@login_required
def create():
    name=request.form.get('name','').strip(); description=request.form.get('description','').strip()
    if not name or len(name)>160:
        flash('Enter a valid organisation name.','error'); return redirect(url_for('org.index'))
    base=slugify(name); slug=base; n=2
    while OrganisationalHub.query.filter_by(slug=slug).first(): slug=f'{base}-{n}'; n+=1
    hub=OrganisationalHub(name=name[:160],slug=slug,description=description[:5000],owner_id=current_user.id)
    db.session.add(hub); db.session.flush()
    db.session.add(OrganisationalHubMember(hub_id=hub.id,user_id=current_user.id,role='owner'))
    db.session.commit(); return redirect(url_for('org.detail', slug=hub.slug))

@bp.get('/<slug>')
@login_required
def detail(slug):
    hub=OrganisationalHub.query.filter_by(slug=slug).first_or_404()
    membership=OrganisationalHubMember.query.filter_by(hub_id=hub.id,user_id=current_user.id).first()
    members=OrganisationalHubMember.query.filter_by(hub_id=hub.id).order_by(desc(OrganisationalHubMember.created_at)).limit(30).all()
    return render_template('hub_detail.html',hub=hub,membership=membership,members=members)

@bp.post('/<slug>/join')
@login_required
def join(slug):
    hub=OrganisationalHub.query.filter_by(slug=slug).first_or_404()
    if not OrganisationalHubMember.query.filter_by(hub_id=hub.id,user_id=current_user.id).first():
        db.session.add(OrganisationalHubMember(hub_id=hub.id,user_id=current_user.id,role='staff')); db.session.commit()
    return redirect(url_for('org.detail',slug=hub.slug))

@bp.post('/<slug>/leave')
@login_required
def leave(slug):
    hub=OrganisationalHub.query.filter_by(slug=slug).first_or_404()
    m=OrganisationalHubMember.query.filter_by(hub_id=hub.id,user_id=current_user.id).first()
    if m and m.role!='owner': db.session.delete(m); db.session.commit()
    return redirect(url_for('org.detail',slug=hub.slug))

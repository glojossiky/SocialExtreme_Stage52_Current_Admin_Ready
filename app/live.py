from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from . import db
from .models import LiveBroadcastSession, LiveBroadcastViewer, LiveChatMessage, LiveReaction, BroadcastModeration, AnalyticsEvent, Notification, now

bp=Blueprint('live', __name__, url_prefix='/live')

def audit(name, **data):
    import json
    db.session.add(AnalyticsEvent(user_id=current_user.id, name=name, metadata_json=json.dumps(data)))

def can_moderate(b):
    return b.owner_id == current_user.id or current_user.role in ('admin','moderator')

@bp.get('/')
@login_required
def studio():
    mine=LiveBroadcastSession.query.filter_by(owner_id=current_user.id).order_by(LiveBroadcastSession.created_at.desc()).limit(20).all()
    live=LiveBroadcastSession.query.filter_by(status='live',visibility='public').order_by(LiveBroadcastSession.started_at.desc()).limit(30).all()
    return render_template('live_studio.html', mine=mine, live=live)

@bp.route('/create', methods=['GET','POST'])
@login_required
def create():
    if request.method=='POST':
        kind=request.form.get('broadcast_type','video')
        if kind not in ('video','radio'):
            kind='video'
        title=request.form.get('title','').strip()[:200]
        if not title:
            flash('Broadcast title is required.','error'); return redirect(url_for('live.create'))
        b=LiveBroadcastSession(owner_id=current_user.id,broadcast_type=kind,title=title,description=request.form.get('description','').strip()[:5000],visibility=request.form.get('visibility','public'),ingest_url=request.form.get('ingest_url','').strip()[:1000],playback_url=request.form.get('playback_url','').strip()[:1000],thumbnail_url=request.form.get('thumbnail_url','').strip()[:1000],status='scheduled')
        db.session.add(b); db.session.flush(); audit('live_broadcast_created',broadcast_id=b.id,broadcast_type=kind); db.session.commit()
        flash('Broadcast created. Start it when you are ready.','success'); return redirect(url_for('live.room',broadcast_id=b.id))
    return render_template('live_create.html')

@bp.get('/<int:broadcast_id>')
@login_required
def room(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if b.visibility=='private' and b.owner_id != current_user.id and current_user.role not in ('admin','moderator'):
        abort(403)
    active=LiveBroadcastViewer.query.filter_by(broadcast_id=b.id,user_id=current_user.id,left_at=None).first()
    if b.status=='live' and not active and b.owner_id != current_user.id:
        v=LiveBroadcastViewer(broadcast_id=b.id,user_id=current_user.id); db.session.add(v); b.viewer_count += 1; b.peak_viewers=max(b.peak_viewers,b.viewer_count); audit('live_view_start',broadcast_id=b.id); db.session.commit()
    return render_template('live_room.html',broadcast=b,can_moderate=can_moderate(b))

@bp.get('/<int:broadcast_id>/waiting-room')
@login_required
def waiting_room(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if b.visibility=='private' and b.owner_id != current_user.id and current_user.role not in ('admin','moderator'):
        abort(403)
    return render_template('broadcast_waiting.html',broadcast=b)

@bp.post('/<int:broadcast_id>/start')
@login_required
def start(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_moderate(b) and __import__('app.broadcast_pro', fromlist=['owner_or_staff']).owner_or_staff(b) is False: abort(403)
    if b.status=='live': return redirect(url_for('live.room',broadcast_id=b.id))
    b.status='live'; b.started_at=now(); audit('live_broadcast_started',broadcast_id=b.id,broadcast_type=b.broadcast_type)
    db.session.add(Notification(user_id=current_user.id,kind='broadcast_live',message=f'Your {b.broadcast_type} broadcast is live: {b.title}'))
    db.session.commit(); flash('Broadcast is live.','success'); return redirect(url_for('live.room',broadcast_id=b.id))

@bp.post('/<int:broadcast_id>/stop')
@login_required
def stop(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_moderate(b): abort(403)
    b.status='ended'; b.ended_at=now();
    for v in b.viewers:
        if v.left_at is None: v.left_at=b.ended_at
    b.viewer_count=0; audit('live_broadcast_ended',broadcast_id=b.id)
    db.session.add(BroadcastModeration(broadcast_id=b.id,moderator_id=current_user.id,action='end_broadcast',reason='Broadcast ended'))
    db.session.commit(); flash('Broadcast ended.','success'); return redirect(url_for('live.studio'))

@bp.post('/<int:broadcast_id>/leave')
@login_required
def leave(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    v=LiveBroadcastViewer.query.filter_by(broadcast_id=b.id,user_id=current_user.id,left_at=None).first()
    if v:
        v.left_at=now(); b.viewer_count=max(0,b.viewer_count-1); audit('live_view_end',broadcast_id=b.id)
        db.session.commit()
    return redirect(url_for('live.studio'))

@bp.post('/<int:broadcast_id>/moderate')
@login_required
def moderate(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_moderate(b): abort(403)
    action=request.form.get('action','remove_chat'); target=request.form.get('target_user_id')
    target_id=int(target) if target and target.isdigit() else None
    reason=request.form.get('reason','').strip()[:500]
    db.session.add(BroadcastModeration(broadcast_id=b.id,moderator_id=current_user.id,target_user_id=target_id,action=action,reason=reason))
    if action=='end_broadcast': b.status='ended'; b.ended_at=now(); b.viewer_count=0
    audit('broadcast_moderation',broadcast_id=b.id,action=action,target_user_id=target_id)
    db.session.commit(); return redirect(url_for('live.room',broadcast_id=b.id))

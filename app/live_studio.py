"""Stage 41 professional Live Studio and viewer experience."""
import json
from datetime import timedelta
from flask import Blueprint, render_template, request, jsonify, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from . import db
from .models import (LiveBroadcastSession, LiveStudioPreference, LiveStudioEvent, LiveChatMute,
                     BroadcastProducer, BroadcastGuest, LiveStreamMetric, LiveRenditionProfile,
                     LiveDvrWindow, LiveReplay, now)

bp=Blueprint('live_studio', __name__, url_prefix='/live-studio')

def can_manage(b):
    return b.owner_id==current_user.id or current_user.role in ('admin','moderator') or BroadcastProducer.query.filter_by(broadcast_id=b.id,user_id=current_user.id,role='producer',status='active').first() is not None

def pref_for(b):
    p=LiveStudioPreference.query.filter_by(broadcast_id=b.id).first()
    if not p:
        p=LiveStudioPreference(broadcast_id=b.id); db.session.add(p); db.session.flush()
    return p

def event(b, kind, details=None):
    db.session.add(LiveStudioEvent(broadcast_id=b.id,user_id=current_user.id if current_user.is_authenticated else None,event_type=kind,details_json=json.dumps(details or {})))

@bp.get('/<int:broadcast_id>')
@login_required
def studio(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    p=pref_for(b); db.session.commit()
    profiles=LiveRenditionProfile.query.filter_by(broadcast_id=b.id).order_by(LiveRenditionProfile.width).all()
    dvr=LiveDvrWindow.query.filter_by(broadcast_id=b.id).order_by(LiveDvrWindow.created_at.desc()).first()
    guests=BroadcastGuest.query.filter_by(broadcast_id=b.id).order_by(BroadcastGuest.created_at.desc()).all()
    producers=BroadcastProducer.query.filter_by(broadcast_id=b.id,status='active').all()
    metrics=LiveStreamMetric.query.filter_by(broadcast_id=b.id).order_by(LiveStreamMetric.recorded_at.desc()).limit(20).all()
    replays=LiveReplay.query.filter_by(broadcast_id=b.id).order_by(LiveReplay.created_at.desc()).limit(20).all()
    return render_template('live_studio_pro.html',broadcast=b,prefs=p,profiles=profiles,dvr=dvr,guests=guests,producers=producers,metrics=metrics,replays=replays)

@bp.post('/<int:broadcast_id>/settings')
@login_required
def settings(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    p=pref_for(b); data=request.get_json(silent=True) or request.form
    for k in ('camera_enabled','microphone_enabled','chat_enabled','reactions_enabled','low_latency_mode'):
        if k in data: setattr(p,k,str(data.get(k)).lower() in ('1','true','yes','on'))
    if data.get('preferred_quality') in ('auto','360p','480p','720p','1080p'): p.preferred_quality=data.get('preferred_quality')
    event(b,'studio_settings_updated',{'quality':p.preferred_quality}); db.session.commit()
    return jsonify(ok=True,settings={k:getattr(p,k) for k in ('camera_enabled','microphone_enabled','chat_enabled','reactions_enabled','low_latency_mode','preferred_quality')})

@bp.post('/<int:broadcast_id>/preflight')
@login_required
def preflight(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    data=request.get_json(silent=True) or {}
    checks={
      'camera': bool(data.get('camera')), 'microphone': bool(data.get('microphone')),
      'network': bool(data.get('network')), 'stream_key': bool(data.get('stream_key')),
      'playback': bool(data.get('playback')),
    }
    ok=all(checks.values()) if b.broadcast_type=='video' else all(checks[k] for k in ('microphone','network','stream_key','playback'))
    event(b,'studio_preflight',{'checks':checks,'ok':ok}); db.session.commit()
    return jsonify(ok=True,ready=ok,checks=checks)

@bp.post('/<int:broadcast_id>/dvr')
@login_required
def dvr(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    try: window=max(30,min(int(request.form.get('window_seconds',request.json.get('window_seconds',60) if request.is_json else 60)),3600))
    except Exception: window=60
    obj=LiveDvrWindow.query.filter_by(broadcast_id=b.id).first()
    if not obj: obj=LiveDvrWindow(broadcast_id=b.id); db.session.add(obj)
    obj.window_seconds=window; obj.status='ready'; event(b,'dvr_window_updated',{'seconds':window}); db.session.commit()
    return jsonify(ok=True,window_seconds=window,playlist_url=obj.playlist_url)

@bp.get('/<int:broadcast_id>/telemetry')
@login_required
def telemetry(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b) and not (b.visibility=='public' and b.status=='live'): abort(403)
    metrics=LiveStreamMetric.query.filter_by(broadcast_id=b.id).order_by(LiveStreamMetric.recorded_at.desc()).limit(50).all()
    return jsonify(ok=True,broadcast_id=b.id,status=b.status,viewer_count=b.viewer_count,peak_viewers=b.peak_viewers,metrics=[{'name':m.metric_name,'value':m.metric_value,'at':m.recorded_at.isoformat() if m.recorded_at else None} for m in metrics])

@bp.post('/<int:broadcast_id>/mute')
@login_required
def mute(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    data=request.get_json(silent=True) or request.form
    try: uid=int(data.get('user_id'))
    except Exception: abort(400)
    minutes=max(1,min(int(data.get('minutes',10)),1440))
    obj=LiveChatMute(broadcast_id=b.id,user_id=uid,moderator_id=current_user.id,expires_at=now()+timedelta(minutes=minutes),reason=str(data.get('reason',''))[:500])
    db.session.add(obj); event(b,'chat_user_muted',{'user_id':uid,'minutes':minutes}); db.session.commit()
    return jsonify(ok=True,mute_id=obj.id,expires_at=obj.expires_at.isoformat())

@bp.post('/<int:broadcast_id>/unmute')
@login_required
def unmute(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not can_manage(b): abort(403)
    try: uid=int((request.get_json(silent=True) or request.form).get('user_id'))
    except Exception: abort(400)
    rows=LiveChatMute.query.filter_by(broadcast_id=b.id,user_id=uid).all()
    for row in rows: db.session.delete(row)
    event(b,'chat_user_unmuted',{'user_id':uid}); db.session.commit()
    return jsonify(ok=True)

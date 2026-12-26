"""Stage 40 advanced live streaming and radio control plane.

Flask remains the authorization/control plane. FFmpeg is used by Celery workers
for optional adaptive transcoding/recording; MediaMTX remains the ingest origin.
"""
import json, os, signal, subprocess, time
from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from . import db
from .models import (LiveBroadcastSession, LiveRenditionProfile, LiveDvrWindow,
                     LiveReplay, LiveStreamControl, BroadcastRecording,
                     RadioStation, RadioStreamEndpoint, RadioStreamMetric, now)

bp = Blueprint('live_advanced', __name__, url_prefix='/live-advanced')

PROFILES = {
    '360p':  (640, 360, 800, 64),
    '480p':  (854, 480, 1400, 96),
    '720p':  (1280, 720, 2800, 128),
    '1080p': (1920, 1080, 5000, 160),
}

def owner_or_mod(b):
    return b.owner_id == current_user.id or current_user.role in ('admin','moderator')

def _base_url():
    return os.getenv('LIVE_HLS_BASE_URL','').rstrip('/')

def _ffmpeg():
    return os.getenv('FFMPEG_BIN','ffmpeg')

def _safe_path(name):
    return ''.join(c if c.isalnum() or c in '-_.' else '_' for c in name)

def _playlist(bid, name):
    base=_base_url()
    return f'{base}/sxt-{bid}/{name}/index.m3u8' if base else ''

def _ensure_control(b):
    c=LiveStreamControl.query.filter_by(broadcast_id=b.id).first()
    if not c:
        c=LiveStreamControl(broadcast_id=b.id)
        db.session.add(c)
        db.session.flush()
    return c

def _ensure_profiles(b):
    for name,(w,h,v,a) in PROFILES.items():
        if not LiveRenditionProfile.query.filter_by(broadcast_id=b.id,name=name).first():
            db.session.add(LiveRenditionProfile(broadcast_id=b.id,name=name,width=w,height=h,video_bitrate_kbps=v,audio_bitrate_kbps=a,playlist_url=_playlist(b.id,name)))

@bp.post('/api/<int:broadcast_id>/prepare')
@login_required
def prepare(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    c=_ensure_control(b); _ensure_profiles(b)
    c.status='ready'; db.session.commit()
    return jsonify(ok=True, broadcast_id=b.id, adaptive=c.adaptive_enabled, dvr=c.dvr_enabled,
                   profiles=[{'name':p.name,'width':p.width,'height':p.height,'video_bitrate_kbps':p.video_bitrate_kbps,'audio_bitrate_kbps':p.audio_bitrate_kbps,'playlist_url':p.playlist_url} for p in b.rendition_profiles])

@bp.post('/api/<int:broadcast_id>/control')
@login_required
def control(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    data=request.get_json(silent=True) or {}; c=_ensure_control(b)
    for key in ('dvr_enabled','recording_enabled','adaptive_enabled','chat_enabled','reactions_enabled'):
        if key in data: setattr(c,key,bool(data[key]))
    if 'target_latency_seconds' in data:
        c.target_latency_seconds=max(1.0,min(float(data['target_latency_seconds']),30.0))
    if 'max_bitrate_kbps' in data:
        c.max_bitrate_kbps=max(256,min(int(data['max_bitrate_kbps']),20000))
    db.session.commit()
    return jsonify(ok=True, control={k:getattr(c,k) for k in ('target_latency_seconds','dvr_enabled','recording_enabled','adaptive_enabled','chat_enabled','reactions_enabled','max_bitrate_kbps')})

@bp.get('/api/<int:broadcast_id>/manifest')
@login_required
def manifest(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if b.visibility=='private' and not owner_or_mod(b): abort(403)
    c=_ensure_control(b)
    profiles=[p for p in b.rendition_profiles if p.status not in ('disabled','failed')]
    return jsonify(ok=True,broadcast_id=b.id,status=b.status,adaptive=c.adaptive_enabled,dvr=c.dvr_enabled,
                   low_latency=True,master_url=b.playback_url,profiles=[{'name':p.name,'url':p.playlist_url,'width':p.width,'height':p.height,'bitrate_kbps':p.video_bitrate_kbps} for p in profiles])

@bp.post('/api/<int:broadcast_id>/dvr')
@login_required
def dvr(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    c=_ensure_control(b); data=request.get_json(silent=True) or {}
    c.dvr_enabled=bool(data.get('enabled',True))
    window=max(10,min(int(data.get('window_seconds',60)),3600))
    seg=max(1,min(int(data.get('segment_duration_seconds',2)),10))
    row=LiveDvrWindow.query.filter_by(broadcast_id=b.id).first()
    if not row: row=LiveDvrWindow(broadcast_id=b.id); db.session.add(row)
    row.window_seconds=window; row.segment_duration_seconds=seg; row.status='ready'
    row.playlist_url=b.playback_url
    db.session.commit()
    return jsonify(ok=True,window_seconds=window,segment_duration_seconds=seg,playlist_url=row.playlist_url)

@bp.post('/api/<int:broadcast_id>/record')
@login_required
def record(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    data=request.get_json(silent=True) or {}
    rec=BroadcastRecording(broadcast_id=b.id,title=str(data.get('title') or 'Broadcast Replay')[:200],status='queued')
    db.session.add(rec); db.session.commit()
    try:
        from .tasks_stage40 import record_live_broadcast
        record_live_broadcast.delay(b.id,rec.id)
    except Exception:
        rec.status='queued'
        db.session.commit()
    return jsonify(ok=True,recording_id=rec.id,status=rec.status),202

@bp.post('/api/<int:broadcast_id>/replay')
@login_required
def replay(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    data=request.get_json(silent=True) or {}
    rec_id=data.get('recording_id')
    rec=db.session.get(BroadcastRecording,rec_id) if rec_id else None
    if rec and rec.broadcast_id!=b.id: abort(400)
    row=LiveReplay(broadcast_id=b.id,recording_id=rec.id if rec else None,title=str(data.get('title') or (rec.title if rec else 'Live Replay'))[:200],playback_url=rec.playback_url if rec else '',duration_seconds=rec.duration_seconds if rec else 0,status='ready' if rec and rec.status=='ready' else 'processing')
    db.session.add(row); db.session.commit()
    return jsonify(ok=True,replay_id=row.id,status=row.status,playback_url=row.playback_url)

@bp.get('/api/<int:broadcast_id>/telemetry')
@login_required
def telemetry(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_mod(b): abort(403)
    metrics=[{'name':m.metric_name,'value':m.metric_value,'recorded_at':m.recorded_at.isoformat() if m.recorded_at else None} for m in b.stream_metrics[-100:]]
    return jsonify(ok=True,status=b.status,viewer_count=b.viewer_count,peak_viewers=b.peak_viewers,metrics=metrics)

@bp.post('/api/radio/<int:station_id>/prepare')
@login_required
def radio_prepare(station_id):
    station=db.session.get(RadioStation,station_id) or abort(404)
    if station.owner_id!=current_user.id and current_user.role not in ('admin','moderator'): abort(403)
    base=_base_url(); name=f'radio-{station.id}'
    endpoint=RadioStreamEndpoint.query.filter_by(station_id=station.id,protocol='HLS').first()
    if not endpoint: endpoint=RadioStreamEndpoint(station_id=station.id,protocol='HLS'); db.session.add(endpoint)
    endpoint.ingest_url=os.getenv('LIVE_INGEST_RTMP_BASE','').rstrip('/')+'/'+name
    endpoint.playback_url=f'{base}/{name}/index.m3u8' if base else ''
    endpoint.status='ready'; station.stream_url=endpoint.playback_url
    db.session.commit()
    return jsonify(ok=True,station_id=station.id,ingest_url=endpoint.ingest_url,playback_url=endpoint.playback_url,protocol='HLS')

@bp.post('/api/radio/<int:station_id>/metric')
@login_required
def radio_metric(station_id):
    station=db.session.get(RadioStation,station_id) or abort(404)
    if station.owner_id!=current_user.id and current_user.role not in ('admin','moderator'): abort(403)
    data=request.get_json(silent=True) or {}
    metric=RadioStreamMetric(station_id=station.id,metric_name=str(data.get('name','listeners'))[:60],metric_value=float(data.get('value',0)))
    db.session.add(metric); db.session.commit()
    return jsonify(ok=True,metric_id=metric.id)

def register(app):
    app.register_blueprint(bp)

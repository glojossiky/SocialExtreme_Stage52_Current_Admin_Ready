"""Stage 39 production live-stream control plane.

The web application owns authorization and broadcast state. Raw media transport is
handled by a dedicated RTMP/SRT -> HLS media server (MediaMTX by default).
Provider credentials and signing secrets stay outside the database.
"""
import hashlib, hmac, json, os, secrets
from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from . import db
from .models import LiveBroadcastSession, BroadcastProvider, BroadcastStreamCredential, BroadcastRecording, now

bp = Blueprint('live_streaming', __name__, url_prefix='/live-streaming')


def _admin_or_owner(b):
    return b.owner_id == current_user.id or current_user.role in ('admin', 'moderator')


def _stream_name(b):
    return f"sxt-{b.id}"


def _provider_config():
    base = os.getenv('LIVE_PUBLIC_BASE_URL', '').rstrip('/')
    ingest = os.getenv('LIVE_INGEST_RTMP_BASE', '').rstrip('/')
    srt = os.getenv('LIVE_INGEST_SRT_BASE', '').rstrip('/')
    hls = os.getenv('LIVE_HLS_BASE_URL', '').rstrip('/')
    return base, ingest, srt, hls


def _provision(b):
    _, rtmp, srt, hls = _provider_config()
    name = _stream_name(b)
    if b.broadcast_type == 'radio':
        playback = f"{hls}/{name}/index.m3u8" if hls else ''
    else:
        playback = f"{hls}/{name}/index.m3u8" if hls else ''
    cred = BroadcastStreamCredential.query.filter_by(broadcast_id=b.id, active=True).first()
    if not cred:
        raw = secrets.token_urlsafe(32)
        cred = BroadcastStreamCredential(broadcast_id=b.id, key_hash=hashlib.sha256(raw.encode()).hexdigest(), key_prefix=raw[:18], active=True)
        db.session.add(cred)
    stream = cred.key_prefix
    b.ingest_url = f"{rtmp}/{name}" if rtmp else b.ingest_url
    b.playback_url = playback
    provider = BroadcastProvider.query.filter_by(broadcast_id=b.id, provider_name='mediamtx').first()
    if not provider:
        provider = BroadcastProvider(broadcast_id=b.id, provider_name='mediamtx', ingest_protocol='RTMP/SRT', playback_protocol='HLS')
        db.session.add(provider)
    provider.ingest_url = b.ingest_url
    provider.playback_url = playback
    provider.enabled = True
    provider.metadata_json = json.dumps({'stream_name': name, 'srt_ingest_url': f'{srt}/{name}' if srt else '', 'hls_low_latency': os.getenv('LIVE_HLS_LOW_LATENCY','false').lower()=='true'})
    return provider, cred, stream


@bp.post('/api/<int:broadcast_id>/provision')
@login_required
def provision(broadcast_id):
    b = db.session.get(LiveBroadcastSession, broadcast_id) or abort(404)
    if not _admin_or_owner(b): abort(403)
    provider, cred, _ = _provision(b)
    db.session.commit()
    return jsonify(ok=True, provider=provider.provider_name, ingest_url=b.ingest_url,
                   srt_ingest_url=json.loads(provider.metadata_json).get('srt_ingest_url',''),
                   playback_url=b.playback_url, stream_key_hint=cred.key_prefix,
                   stream_key='not_returned_after_provisioning')


@bp.get('/api/<int:broadcast_id>/health')
@login_required
def health(broadcast_id):
    b = db.session.get(LiveBroadcastSession, broadcast_id) or abort(404)
    if b.visibility == 'private' and not _admin_or_owner(b): abort(403)
    p = BroadcastProvider.query.filter_by(broadcast_id=b.id, provider_name='mediamtx', enabled=True).first()
    return jsonify(ok=True, broadcast_id=b.id, status=b.status, ingest_configured=bool(b.ingest_url),
                   playback_configured=bool(b.playback_url), viewer_count=b.viewer_count,
                   peak_viewers=b.peak_viewers, provider=p.provider_name if p else None)


@bp.post('/api/webhook/mediamtx')
def mediamtx_webhook():
    secret = os.getenv('LIVE_WEBHOOK_SECRET','')
    supplied = request.headers.get('X-Live-Webhook-Secret','')
    if secret and not hmac.compare_digest(secret, supplied): return jsonify(error='unauthorized'), 401
    data = request.get_json(silent=True) or {}
    event = data.get('event','')
    path = (data.get('path') or '').strip()
    if not path.startswith('sxt-'): return jsonify(ok=True, ignored=True)
    try: broadcast_id = int(path.split('-',1)[1])
    except Exception: return jsonify(ok=True, ignored=True)
    b = db.session.get(LiveBroadcastSession, broadcast_id)
    if not b: return jsonify(ok=True, ignored=True)
    if event in ('publish','publisher_start','stream_started'):
        b.status='live'; b.started_at=b.started_at or now()
    elif event in ('unpublish','publisher_stop','stream_stopped'):
        b.status='ended'; b.ended_at=now(); b.viewer_count=0
    db.session.commit()
    return jsonify(ok=True)


@bp.post('/api/<int:broadcast_id>/recording')
@login_required
def recording(broadcast_id):
    b = db.session.get(LiveBroadcastSession, broadcast_id) or abort(404)
    if not _admin_or_owner(b): abort(403)
    rec = BroadcastRecording(broadcast_id=b.id, title=request.json.get('title','Broadcast Replay')[:200] if request.is_json else 'Broadcast Replay', status='processing')
    db.session.add(rec); db.session.commit()
    return jsonify(ok=True, recording_id=rec.id, status=rec.status), 202


def register(app):
    app.register_blueprint(bp)

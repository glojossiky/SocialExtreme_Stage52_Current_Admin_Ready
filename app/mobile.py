import json, os, uuid
from pathlib import Path
from flask import Blueprint, current_app, jsonify, render_template, request, abort
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from . import db
from .models import PushSubscription, UserNotificationPreference, MediaAsset, AnalyticsEvent

bp=Blueprint('mobile', __name__, url_prefix='/mobile')


def preferences_for_user():
    pref=UserNotificationPreference.query.filter_by(user_id=current_user.id).first()
    if not pref:
        pref=UserNotificationPreference(user_id=current_user.id)
        db.session.add(pref); db.session.commit()
    return pref


def _media_kind(filename, mime):
    ext=Path(filename).suffix.lower().lstrip('.')
    groups={'video':{'webm','mp4','mov','m4v'},'audio':{'webm','ogg','wav','mp3','m4a','aac'}}
    for kind, exts in groups.items():
        if ext in exts and (not mime or mime.startswith(kind+'/') or (kind=='audio' and mime=='video/webm')):
            return kind
    return None

@bp.get('/')
@login_required
def dashboard():
    pref=preferences_for_user()
    return render_template('mobile_dashboard.html', pref=pref)

@bp.get('/record')
@login_required
def recorder():
    return render_template('mobile_recorder.html')

@bp.get('/live-preflight')
@login_required
def live_preflight():
    return render_template('mobile_live_preflight.html')

@bp.get('/push')
@login_required
def push_settings():
    pref=preferences_for_user()
    return render_template('push_settings.html', pref=pref, vapid_public_key=os.getenv('VAPID_PUBLIC_KEY',''))

@bp.post('/push/subscribe')
@login_required
def push_subscribe():
    data=request.get_json(silent=True) or {}
    endpoint=str(data.get('endpoint','')).strip()
    keys=data.get('keys') or {}
    p256dh=str(keys.get('p256dh','')).strip(); auth=str(keys.get('auth','')).strip()
    if not endpoint or not p256dh or not auth or len(endpoint)>5000:
        return jsonify(ok=False,error='Invalid push subscription.'),400
    row=PushSubscription.query.filter_by(endpoint=endpoint).first()
    if row:
        row.user_id=current_user.id; row.p256dh=p256dh; row.auth=auth; row.user_agent=(request.headers.get('User-Agent') or '')[:500]; row.active=True
    else:
        row=PushSubscription(user_id=current_user.id,endpoint=endpoint,p256dh=p256dh,auth=auth,user_agent=(request.headers.get('User-Agent') or '')[:500])
        db.session.add(row)
    pref=preferences_for_user(); pref.push_enabled=True
    db.session.add(AnalyticsEvent(user_id=current_user.id,name='push_subscription_registered',metadata_json='{}'))
    db.session.commit()
    return jsonify(ok=True)

@bp.post('/push/unsubscribe')
@login_required
def push_unsubscribe():
    data=request.get_json(silent=True) or {}; endpoint=str(data.get('endpoint','')).strip()
    if endpoint:
        row=PushSubscription.query.filter_by(endpoint=endpoint,user_id=current_user.id).first()
        if row: row.active=False; db.session.commit()
    return jsonify(ok=True)

@bp.post('/push/preferences')
@login_required
def push_preferences():
    pref=preferences_for_user()
    for name in ('push_enabled','live_enabled','messages_enabled','mentions_enabled','marketing_enabled'):
        if name in request.form: setattr(pref,name,request.form.get(name)=='1')
    db.session.commit()
    return jsonify(ok=True,preferences={k:getattr(pref,k) for k in ('push_enabled','live_enabled','messages_enabled','mentions_enabled','marketing_enabled')})

@bp.post('/record/upload')
@login_required
def record_upload():
    f=request.files.get('file')
    if not f or not f.filename: return jsonify(ok=False,error='No recording supplied.'),400
    kind=_media_kind(f.filename,f.mimetype or '')
    if not kind: return jsonify(ok=False,error='Unsupported recording format.'),400
    max_bytes=100*1024*1024 if kind=='video' else 50*1024*1024
    data=f.read(max_bytes+1)
    if len(data)>max_bytes: return jsonify(ok=False,error='Recording is too large.'),413
    safe=secure_filename(f.filename) or ('recording.webm' if kind=='video' else 'recording.webm')
    ext=Path(safe).suffix.lower() or '.webm'; stored=f'{uuid.uuid4().hex}{ext}'
    out=Path(current_app.config['UPLOAD_FOLDER'])/stored; out.write_bytes(data)
    asset=MediaAsset(owner_id=current_user.id,original_name=safe[:255],stored_name=stored,media_type=kind,mime_type=(f.mimetype or 'application/octet-stream')[:100],size_bytes=len(data))
    db.session.add(asset); db.session.add(AnalyticsEvent(user_id=current_user.id,name='mobile_recording_uploaded',metadata_json=json.dumps({'media_type':kind}))); db.session.commit()
    return jsonify(ok=True,asset_id=asset.id,media_type=kind,stored_name=stored,message='Recording uploaded to your private media library.')

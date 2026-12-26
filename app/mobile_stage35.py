"""Stage 35 mobile notification, sync, and resumable-upload APIs.

Provider-neutral: FCM/APNs credentials are deliberately not stored here. A production
worker can consume the returned push payloads and deliver them through the selected
provider. Resumable uploads use a temporary server-side staging area and finalize into
an existing MediaAsset through the Stage 34 processing pipeline.
"""
import json, os, secrets, time
from flask import Blueprint, jsonify, request, current_app
from . import db
from .mobile_api import mobile_auth
from .models import MediaAsset, MediaProcessingJob, Notification, Post, now

bp = Blueprint('mobile_stage35', __name__, url_prefix='/api/v1')


def _staging_root():
    root = os.path.join(current_app.config['UPLOAD_FOLDER'], 'mobile', 'resumable')
    os.makedirs(root, exist_ok=True)
    return root


def _manifest(uid, upload_id):
    return os.path.join(_staging_root(), f'{uid}_{upload_id}.json')


def _load(uid, upload_id):
    path = _manifest(uid, upload_id)
    if not os.path.exists(path): return None, path
    with open(path, 'r', encoding='utf-8') as fh: return json.load(fh), path


def _save(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh: json.dump(data, fh)
    os.replace(tmp, path)


@bp.post('/sync')
@mobile_auth
def sync():
    """Bounded delta sync for reconnecting mobile clients."""
    since = request.args.get('since', '')
    limit = min(max(int(request.args.get('limit', 30)), 1), 50)
    q = Notification.query.filter_by(user_id=request.mobile_user.id)
    if since:
        try: q = q.filter(Notification.created_at > __import__('datetime').datetime.fromisoformat(since.replace('Z','+00:00')).replace(tzinfo=None))
        except ValueError: return jsonify(error='invalid_since'), 400
    notifications = q.order_by(Notification.created_at.asc()).limit(limit).all()
    feed = Post.query.filter(Post.visibility == 'public').order_by(Post.id.desc()).limit(min(limit, 20)).all()
    return jsonify(server_time=now().isoformat(), notifications=[
        {'id': n.id, 'kind': n.kind, 'message': n.message, 'read': n.is_read, 'created_at': n.created_at.isoformat()}
        for n in notifications
    ], feed=[{'id': p.id, 'username': p.user.username, 'body': p.body, 'media_type': p.media_type,
              'media_url': p.media_url, 'created_at': p.created_at.isoformat()} for p in feed])


@bp.post('/notifications/read')
@mobile_auth
def read_notifications():
    data = request.get_json(silent=True) or {}
    ids = data.get('ids') if isinstance(data.get('ids'), list) else []
    ids = [int(x) for x in ids[:100] if str(x).isdigit()]
    if ids:
        Notification.query.filter(Notification.user_id == request.mobile_user.id, Notification.id.in_(ids)).update({'is_read': True}, synchronize_session=False)
        db.session.commit()
    return jsonify(ok=True, marked=len(ids))


@bp.post('/push/payload')
@mobile_auth
def push_payload():
    """Return a provider-neutral push payload for a notification id.

    The app server can hand this payload to FCM/APNs in a worker; no provider secret
    or device credential is returned to the client.
    """
    data = request.get_json(silent=True) or {}
    nid = data.get('notification_id')
    if not str(nid).isdigit(): return jsonify(error='notification_id_required'), 400
    n = db.session.get(Notification, int(nid))
    if not n or n.user_id != request.mobile_user.id: return jsonify(error='not_found'), 404
    return jsonify(provider='generic', payload={'title':'Social Extreme','body':n.message,
        'data':{'notification_id':n.id,'kind':n.kind,'deep_link':f'socialextreme://notifications/{n.id}'}})


@bp.post('/media/resumable/init')
@mobile_auth
def init_upload():
    data = request.get_json(silent=True) or {}
    kind = str(data.get('media_type','')).lower()
    name = str(data.get('filename','')).strip()[:255]
    total = int(data.get('total_bytes',0) or 0)
    limits = {'image':15*1024*1024,'audio':50*1024*1024,'video':100*1024*1024}
    if kind not in limits or not name or total <= 0 or total > limits[kind]:
        return jsonify(error='invalid_upload'), 400
    upload_id = secrets.token_urlsafe(18)
    data = {'id':upload_id,'user_id':request.mobile_user.id,'media_type':kind,'filename':name,'total_bytes':total,'received':0,'created_at':time.time()}
    _save(_manifest(request.mobile_user.id, upload_id), data)
    open(os.path.join(_staging_root(), f'{request.mobile_user.id}_{upload_id}.part'),'wb').close()
    return jsonify(upload_id=upload_id, chunk_size=1024*1024, received_bytes=0, status='created'), 201


@bp.put('/media/resumable/<upload_id>')
@mobile_auth
def upload_chunk(upload_id):
    meta, manifest_path = _load(request.mobile_user.id, upload_id)
    if not meta: return jsonify(error='upload_not_found'), 404
    body = request.get_data()
    offset = int(request.headers.get('X-Upload-Offset','-1'))
    if offset != meta['received'] or not body: return jsonify(error='invalid_offset', expected_offset=meta['received']), 409
    if meta['received'] + len(body) > meta['total_bytes']: return jsonify(error='chunk_exceeds_total'), 413
    part = os.path.join(_staging_root(), f'{request.mobile_user.id}_{upload_id}.part')
    with open(part,'ab') as fh: fh.write(body)
    meta['received'] += len(body); _save(manifest_path, meta)
    return jsonify(upload_id=upload_id, received_bytes=meta['received'], complete=meta['received']==meta['total_bytes'])


@bp.post('/media/resumable/<upload_id>/complete')
@mobile_auth
def complete_upload(upload_id):
    meta, manifest_path = _load(request.mobile_user.id, upload_id)
    if not meta: return jsonify(error='upload_not_found'), 404
    if meta['received'] != meta['total_bytes']: return jsonify(error='upload_incomplete', received_bytes=meta['received'], total_bytes=meta['total_bytes']), 409
    part = os.path.join(_staging_root(), f'{request.mobile_user.id}_{upload_id}.part')
    ext = os.path.splitext(meta['filename'])[1].lower()[:12]
    folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'mobile', meta['media_type']); os.makedirs(folder, exist_ok=True)
    stored = secrets.token_hex(18)+ext; final_rel=os.path.join('mobile',meta['media_type'],stored); final=os.path.join(current_app.config['UPLOAD_FOLDER'],final_rel)
    os.replace(part, final)
    mime = {'image':'image/jpeg','video':'video/mp4','audio':'audio/mpeg'}[meta['media_type']]
    asset=MediaAsset(owner_id=request.mobile_user.id, original_name=meta['filename'], stored_name=final_rel, media_type=meta['media_type'], mime_type=mime, size_bytes=meta['total_bytes'], created_at=now())
    db.session.add(asset); db.session.flush(); db.session.add(MediaProcessingJob(media_id=asset.id, job_type='mobile_resumable_ingest', status='queued')); db.session.commit()
    os.remove(manifest_path)
    return jsonify(id=asset.id, status='queued', processing='queued'), 201

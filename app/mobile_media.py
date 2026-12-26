"""Stage 34 mobile media upload and playback metadata APIs.

Uploads are authenticated with the existing Stage 30 bearer token. The endpoint is
intentionally provider-neutral: local development stores the asset using the existing
media upload service, while production can swap storage/CDN without changing clients.
"""
import os
import secrets
from flask import Blueprint, jsonify, request, current_app
from . import db
from .mobile_api import mobile_auth
from .models import MediaAsset, MediaProcessingJob, now

bp = Blueprint('mobile_media', __name__, url_prefix='/api/v1/media')
_ALLOWED = {
    'image': {'image/jpeg', 'image/png', 'image/webp'},
    'video': {'video/mp4', 'video/webm', 'video/quicktime'},
    'audio': {'audio/mpeg', 'audio/mp4', 'audio/wav', 'audio/x-wav', 'audio/ogg', 'audio/webm'},
}
_MAX = {'image': 15 * 1024 * 1024, 'audio': 50 * 1024 * 1024, 'video': 100 * 1024 * 1024}


def _safe_ext(name):
    return os.path.splitext(name or '')[1].lower()[:12]


@bp.post('/upload')
@mobile_auth
def upload():
    kind = str(request.form.get('media_type', '')).strip().lower()
    if kind not in _ALLOWED:
        return jsonify(error='invalid_media_type'), 400
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify(error='file_required'), 400
    mime = (file.mimetype or '').lower()
    if mime not in _ALLOWED[kind]:
        return jsonify(error='unsupported_mime_type'), 415
    data = file.read(_MAX[kind] + 1)
    if len(data) > _MAX[kind]:
        return jsonify(error='file_too_large', max_bytes=_MAX[kind]), 413
    folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'mobile', kind)
    os.makedirs(folder, exist_ok=True)
    stored = secrets.token_hex(18) + _safe_ext(file.filename)
    path = os.path.join(folder, stored)
    with open(path, 'wb') as fh:
        fh.write(data)
    asset = MediaAsset(owner_id=request.mobile_user.id, original_name=file.filename[:255],
                       stored_name=os.path.join('mobile', kind, stored), media_type=kind,
                       mime_type=mime, size_bytes=len(data), created_at=now())
    db.session.add(asset); db.session.flush()
    db.session.add(MediaProcessingJob(media_id=asset.id, job_type='mobile_ingest', status='queued'))
    db.session.commit()
    return jsonify(id=asset.id, media_type=kind, mime_type=mime, size_bytes=len(data),
                   status='queued', processing='queued'), 201


@bp.get('/<int:asset_id>')
@mobile_auth
def metadata(asset_id):
    asset = db.session.get(MediaAsset, asset_id)
    if not asset or asset.owner_id != request.mobile_user.id:
        return jsonify(error='not_found'), 404
    return jsonify(id=asset.id, media_type=asset.media_type, mime_type=asset.mime_type,
                   original_name=asset.original_name, size_bytes=asset.size_bytes,
                   processing_jobs=[{'id': j.id, 'type': j.job_type, 'status': j.status}
                                    for j in MediaProcessingJob.query.filter_by(media_id=asset.id).all()])

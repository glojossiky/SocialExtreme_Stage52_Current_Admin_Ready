import os, uuid
from datetime import timedelta
from pathlib import Path
from flask import Blueprint, current_app, request, redirect, url_for, flash, send_from_directory, abort, render_template
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from . import db
from .models import MediaAsset, Story, AnalyticsEvent, MediaProcessingJob, now

bp=Blueprint('media', __name__, url_prefix='/media')

ALLOWED = {
    'image': {'png','jpg','jpeg','gif','webp'},
    'video': {'mp4','webm','mov','m4v'},
    'audio': {'mp3','wav','ogg','m4a','aac'},
}
MIME_PREFIX = {'image':'image/', 'video':'video/', 'audio':'audio/'}
MAX_BYTES = {'image': 15*1024*1024, 'video': 100*1024*1024, 'audio': 50*1024*1024}


def media_kind(filename, mime):
    ext=Path(filename).suffix.lower().lstrip('.')
    for kind, exts in ALLOWED.items():
        if ext in exts and (not mime or mime.startswith(MIME_PREFIX[kind])):
            return kind
    return None

@bp.get('/upload')
@login_required
def upload_page():
    return render_template('upload.html')

@bp.post('/upload')
@login_required
def upload():
    f=request.files.get('file')
    caption=request.form.get('caption','').strip()[:500]
    make_story=request.form.get('make_story') == '1'
    if not f or not f.filename:
        flash('Choose an image, video or audio file.','error'); return redirect(url_for('media.upload_page'))
    kind=media_kind(f.filename, f.mimetype or '')
    if not kind:
        flash('Unsupported file type or MIME type.','error'); return redirect(url_for('media.upload_page'))
    # Read once so size is checked before persistence.
    data=f.read(MAX_BYTES[kind] + 1)
    if len(data) > MAX_BYTES[kind]:
        flash(f'{kind.title()} file is too large. Maximum is {MAX_BYTES[kind]//(1024*1024)} MB.','error'); return redirect(url_for('media.upload_page'))
    safe=secure_filename(f.filename) or 'upload'
    ext=Path(safe).suffix.lower()
    stored=f'{uuid.uuid4().hex}{ext}'
    out=Path(current_app.config['UPLOAD_FOLDER']) / stored
    out.write_bytes(data)
    asset=MediaAsset(owner_id=current_user.id, original_name=safe[:255], stored_name=stored, media_type=kind, mime_type=(f.mimetype or 'application/octet-stream')[:100], size_bytes=len(data))
    if kind=='image':
        try:
            from PIL import Image
            with Image.open(out) as im:
                asset.width, asset.height = im.size
        except Exception:
            out.unlink(missing_ok=True); flash('The image could not be decoded.','error'); return redirect(url_for('media.upload_page'))
    db.session.add(asset); db.session.flush()
    if kind == "image":
        try:
            from .media_delivery import optimize_image
            optimize_image(asset.id)
        except Exception as exc:
            current_app.logger.warning("image optimization deferred: %s", exc)
    else:
        db.session.add(MediaProcessingJob(media_id=asset.id, job_type=f"{kind}_transcode", status="queued"))
    if make_story:
        db.session.add(Story(user_id=current_user.id, media_id=asset.id, caption=caption, expires_at=now()+timedelta(hours=24)))
        event='story_created'
        message='Story uploaded and will expire after 24 hours.'
    else:
        event='media_uploaded'
        message='Media uploaded successfully. You can use this asset in the next media-post stage.'
    db.session.add(AnalyticsEvent(user_id=current_user.id,name=event,metadata_json='{"media_type":"%s"}' % kind))
    db.session.commit(); flash(message,'success'); return redirect(url_for('web.home'))

@bp.get('/file/<path:stored_name>')
@login_required
def file(stored_name):
    asset=MediaAsset.query.filter_by(stored_name=stored_name).first_or_404()
    if asset.owner_id != current_user.id:
        active_story=Story.query.filter_by(media_id=asset.id).filter(Story.expires_at>now()).first()
        if not active_story:
            abort(403)
    return send_from_directory(current_app.config['UPLOAD_FOLDER'], asset.stored_name, as_attachment=False, download_name=asset.original_name)

"""Stage 36 production media storage, CDN, signing and security-scan controls."""
import hashlib, hmac, os, secrets
from datetime import datetime, timedelta
from pathlib import Path
from flask import Blueprint, current_app, abort, jsonify
from flask_login import login_required, current_user
from . import db
from .models import MediaAsset, MediaProcessingJob, now

bp = Blueprint('media_platform', __name__, url_prefix='/media-platform')

class ObjectStorageAdapter:
    name = 'local'
    def object_key(self, asset):
        return f"media/{asset.stored_name}"
    def public_url(self, key):
        base = os.getenv('OBJECT_STORAGE_PUBLIC_URL', '').rstrip('/')
        return f"{base}/{key}" if base else None
    def exists(self, key):
        root = Path(current_app.config['UPLOAD_FOLDER'])
        return (root / key).exists()

class CDNAdapter:
    name = 'cdn'
    def url(self, key):
        base = os.getenv('CDN_BASE_URL', '').rstrip('/')
        return f"{base}/{key}" if base else None

STORAGE = ObjectStorageAdapter()
CDN = CDNAdapter()

def _secret():
    return current_app.config.get('SECRET_KEY', 'dev-only').encode()

def signed_url(asset_id, key, expires_minutes=15):
    exp = int((datetime.utcnow() + timedelta(minutes=expires_minutes)).timestamp())
    payload = f'{asset_id}:{exp}:{key}'.encode()
    sig = hmac.new(_secret(), payload, hashlib.sha256).hexdigest()
    return f'/media-platform/signed/{asset_id}?exp={exp}&sig={sig}'

def verify_signature(asset_id, key, exp, sig):
    try:
        if int(exp) < int(datetime.utcnow().timestamp()): return False
        payload = f'{asset_id}:{int(exp)}:{key}'.encode()
        expected = hmac.new(_secret(), payload, hashlib.sha256).hexdigest()
        return secrets.compare_digest(expected, sig)
    except (TypeError, ValueError):
        return False

@bp.get('/api/<int:asset_id>/delivery')
@login_required
def delivery(asset_id):
    asset = db.session.get(MediaAsset, asset_id) or abort(404)
    if asset.owner_id != current_user.id: abort(403)
    key = STORAGE.object_key(asset)
    cdn = CDN.url(key)
    return jsonify(asset_id=asset.id, storage_key=key, storage_provider=STORAGE.name,
                   cdn_enabled=bool(cdn), cdn_url=cdn,
                   signed_url=signed_url(asset.id, key), expires_minutes=15)

@bp.post('/api/<int:asset_id>/scan')
@login_required
def queue_scan(asset_id):
    asset = db.session.get(MediaAsset, asset_id) or abort(404)
    if asset.owner_id != current_user.id: abort(403)
    scan = MediaSecurityScan.query.filter_by(media_id=asset.id).first()
    if not scan:
        scan = MediaSecurityScan(media_id=asset.id, status='queued', scanner='provider-neutral')
        db.session.add(scan)
    else:
        scan.status = 'queued'; scan.error_message = ''
    db.session.add(MediaProcessingJob(media_id=asset.id, job_type='security_scan', status='queued'))
    db.session.commit()
    return jsonify(ok=True, status=scan.status, message='Security scan queued for the media worker.')

@bp.get('/api/<int:asset_id>/security')
@login_required
def security_status(asset_id):
    asset = db.session.get(MediaAsset, asset_id) or abort(404)
    if asset.owner_id != current_user.id: abort(403)
    scan = MediaSecurityScan.query.filter_by(media_id=asset.id).first()
    return jsonify(asset_id=asset.id, status=scan.status if scan else 'not_scanned',
                   scanner=scan.scanner if scan else None,
                   scanned_at=scan.scanned_at.isoformat() if scan and scan.scanned_at else None,
                   error=scan.error_message if scan else None)

@bp.get('/signed/<int:asset_id>')
def signed(asset_id):
    from flask import request, send_file
    asset = db.session.get(MediaAsset, asset_id) or abort(404)
    key = STORAGE.object_key(asset)
    if not verify_signature(asset.id, key, request.args.get('exp'), request.args.get('sig')): abort(403)
    scan = MediaSecurityScan.query.filter_by(media_id=asset.id).first()
    if scan and scan.status not in ('clean', 'not_required'): abort(403)
    path = Path(current_app.config['UPLOAD_FOLDER']) / asset.stored_name
    if not path.exists(): abort(404)
    response = send_file(path, mimetype=asset.mime_type, conditional=True)
    response.headers['Cache-Control'] = 'private, max-age=300'
    return response

class MediaSecurityScan(db.Model):
    __tablename__ = 'media_security_scan'
    id = db.Column(db.Integer, primary_key=True)
    media_id = db.Column(db.Integer, db.ForeignKey('media_asset.id'), nullable=False, unique=True, index=True)
    scanner = db.Column(db.String(80), default='provider-neutral', nullable=False)
    status = db.Column(db.String(30), default='queued', nullable=False, index=True)
    sha256 = db.Column(db.String(64), default='')
    scanned_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=now)
    media = db.relationship('MediaAsset', backref=db.backref('security_scan', uselist=False, cascade='all, delete-orphan'))

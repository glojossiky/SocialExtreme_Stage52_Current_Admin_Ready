import hashlib
import secrets
from datetime import timedelta, timezone
from functools import wraps
from flask import Blueprint, jsonify, request, current_app, send_from_directory
from werkzeug.security import check_password_hash
from . import db
from .models import User, Post, Notification, now

bp = Blueprint('mobile_api', __name__, url_prefix='/api/v1')

ACCESS_MINUTES = 30
REFRESH_DAYS = 30


def _hash(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _token_expired(expires_at):
    if expires_at is None:
        return True
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= now()


def _bearer():
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        return None
    return header[7:].strip() or None


def _device_for_token(raw):
    from .models import MobileSessionToken
    row = MobileSessionToken.query.filter_by(access_token_hash=_hash(raw), revoked_at=None).first()
    if not row or _token_expired(row.access_expires_at):
        return None
    row.last_used_at = now()
    return row


def mobile_auth(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        raw = _bearer()
        token = _device_for_token(raw) if raw else None
        if not token:
            return jsonify(error='unauthorized', message='A valid mobile access token is required.'), 401
        user = db.session.get(User, token.user_id)
        if not user or not user.is_active_account:
            return jsonify(error='account_unavailable'), 403
        request.mobile_user = user
        request.mobile_token = token
        return fn(*args, **kwargs)
    return wrapped


def _issue_tokens(user, device, rotate_refresh=False):
    from .models import MobileSessionToken
    access = secrets.token_urlsafe(36)
    refresh = secrets.token_urlsafe(48)
    token = MobileSessionToken(
        user_id=user.id,
        device_id=device.id,
        access_token_hash=_hash(access),
        refresh_token_hash=_hash(refresh) if refresh else device.refresh_token_hash,
        access_expires_at=now() + timedelta(minutes=ACCESS_MINUTES),
        refresh_expires_at=now() + timedelta(days=REFRESH_DAYS),
        created_at=now(),
    )
    db.session.add(token)
    db.session.flush()
    return access, refresh


def _user_payload(user):
    return {
        'id': user.id,
        'username': user.username,
        'display_name': user.display_name,
        'avatar_url': user.avatar_url,
        'email_verified': bool(user.email_verified),
        'role': user.role,
    }



@bp.post('/auth/register')
def register_mobile():
    data = request.get_json(silent=True) or {}
    username = str(data.get('username', '')).strip().lower()[:80]
    email = str(data.get('email', '')).strip().lower()[:200]
    password = str(data.get('password', ''))
    fingerprint = str(data.get('device_fingerprint', '')).strip()[:128]
    if not username or not email or len(password) < 8 or not fingerprint:
        return jsonify(error='invalid_request', message='username, email, password (8+), and device_fingerprint are required.'), 400
    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify(error='account_exists'), 409
    from werkzeug.security import generate_password_hash
    user = User(username=username, email=email, display_name=username)
    user.password_hash = generate_password_hash(password)
    db.session.add(user); db.session.flush()
    from .models import MobileDevice
    device = MobileDevice(user_id=user.id, device_name=str(data.get('device_name', 'Mobile device'))[:120],
                          platform=str(data.get('platform', 'unknown'))[:30], device_fingerprint=fingerprint)
    db.session.add(device); db.session.flush()
    access, refresh = _issue_tokens(user, device, rotate_refresh=True)
    db.session.commit()
    return jsonify(access_token=access, refresh_token=refresh, token_type='Bearer',
                   expires_in=ACCESS_MINUTES * 60, user=_user_payload(user)), 201

@bp.post('/auth/login')
def login():
    data = request.get_json(silent=True) or {}
    identifier = str(data.get('identifier', '')).strip().lower()
    password = str(data.get('password', ''))
    device_name = str(data.get('device_name', 'Mobile device')).strip()[:120] or 'Mobile device'
    platform = str(data.get('platform', 'unknown')).strip()[:30] or 'unknown'
    if not identifier or not password or not str(data.get('device_fingerprint', '')).strip():
        return jsonify(error='invalid_request', message='identifier, password, and device_fingerprint are required.'), 400
    user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(error='invalid_credentials'), 401
    if not user.is_active_account:
        return jsonify(error='account_disabled'), 403
    from .models import MobileDevice
    device = MobileDevice.query.filter_by(user_id=user.id, device_fingerprint=str(data.get('device_fingerprint', '')).strip()[:128]).first() if data.get('device_fingerprint') else None
    if not device:
        device = MobileDevice(user_id=user.id, device_name=device_name, platform=platform, device_fingerprint=str(data.get('device_fingerprint', '')).strip()[:128], push_token=str(data.get('push_token', '')).strip()[:1000])
        db.session.add(device); db.session.flush()
    else:
        device.device_name = device_name; device.platform = platform; device.last_seen_at = now()
        if data.get('push_token'): device.push_token = str(data.get('push_token'))[:1000]
    access, refresh = _issue_tokens(user, device, rotate_refresh=True)
    db.session.commit()
    return jsonify(access_token=access, refresh_token=refresh, token_type='Bearer', expires_in=ACCESS_MINUTES*60, user=_user_payload(user))


@bp.post('/auth/refresh')
def refresh():
    data = request.get_json(silent=True) or {}
    raw = str(data.get('refresh_token', '')).strip()
    if not raw:
        return jsonify(error='invalid_request'), 400
    from .models import MobileSessionToken
    old = MobileSessionToken.query.filter_by(refresh_token_hash=_hash(raw), revoked_at=None).order_by(MobileSessionToken.created_at.desc()).first()
    if not old or _token_expired(old.refresh_expires_at):
        return jsonify(error='invalid_refresh_token'), 401
    user = db.session.get(User, old.user_id)
    device = db.session.get(__import__('app.models', fromlist=['MobileDevice']).MobileDevice, old.device_id)
    if not user or not device or not user.is_active_account:
        return jsonify(error='account_unavailable'), 403
    old.revoked_at = now()
    access, new_refresh = _issue_tokens(user, device, rotate_refresh=True)
    db.session.commit()
    return jsonify(access_token=access, refresh_token=new_refresh, token_type='Bearer', expires_in=ACCESS_MINUTES*60)


@bp.post('/auth/logout')
@mobile_auth
def logout():
    request.mobile_token.revoked_at = now()
    db.session.commit()
    return jsonify(ok=True)


@bp.get('/me')
@mobile_auth
def me():
    return jsonify(user=_user_payload(request.mobile_user), device_id=request.mobile_token.device_id)


@bp.get('/feed')
@mobile_auth
def feed():
    limit = min(max(int(request.args.get('limit', 20)), 1), 50)
    cursor = request.args.get('before')
    query = Post.query.filter(Post.visibility == 'public')
    if cursor and cursor.isdigit():
        query = query.filter(Post.id < int(cursor))
    rows = query.order_by(Post.id.desc()).limit(limit).all()
    return jsonify(items=[{
        'id': p.id, 'username': p.user.username, 'display_name': p.user.display_name,
        'body': p.body, 'media_type': p.media_type, 'media_url': p.media_url,
        'created_at': p.created_at.isoformat(), 'likes': len(p.reactions), 'comments': len(p.comments)
    } for p in rows], next_cursor=str(rows[-1].id) if rows else None)


@bp.get('/notifications')
@mobile_auth
def notifications():
    limit = min(max(int(request.args.get('limit', 30)), 1), 50)
    rows = Notification.query.filter_by(user_id=request.mobile_user.id).order_by(Notification.created_at.desc()).limit(limit).all()
    return jsonify(items=[{'id': n.id, 'kind': n.kind, 'message': n.message, 'read': n.is_read, 'created_at': n.created_at.isoformat()} for n in rows])


@bp.post('/devices/register')
@mobile_auth
def register_device():
    from .models import MobileDevice
    data = request.get_json(silent=True) or {}
    fingerprint = str(data.get('device_fingerprint', '')).strip()[:128]
    if not fingerprint:
        return jsonify(error='device_fingerprint_required'), 400
    row = MobileDevice.query.filter_by(user_id=request.mobile_user.id, device_fingerprint=fingerprint).first()
    if not row:
        row = MobileDevice(user_id=request.mobile_user.id, device_fingerprint=fingerprint)
        db.session.add(row)
    row.device_name = str(data.get('device_name', row.device_name or 'Mobile device'))[:120]
    row.platform = str(data.get('platform', row.platform or 'unknown'))[:30]
    row.app_version = str(data.get('app_version', row.app_version or ''))[:40]
    row.push_token = str(data.get('push_token', row.push_token or ''))[:1000]
    row.last_seen_at = now(); row.active = True
    db.session.commit()
    return jsonify(ok=True, device_id=row.id)


@bp.get('/bootstrap')
@mobile_auth
def bootstrap():
    """Return the authenticated mobile app bootstrap payload.

    This endpoint intentionally contains only non-sensitive app configuration and
    the current user's public/account state. Tokens are never included here.
    """
    return jsonify(
        api_version='v1',
        minimum_app_version='1.0.0',
        user=_user_payload(request.mobile_user),
        device_id=request.mobile_token.device_id,
        features={
            'push_notifications': True, 'deep_links': True,
            'media_capture': True, 'live_broadcast': True,
            'podcast': True, 'radio': True, 'exchange_zone': True, 'happening': True,
        },
    )

@bp.post('/devices/unregister')
@mobile_auth
def unregister_device():
    from .models import MobileDevice
    device = db.session.get(MobileDevice, request.mobile_token.device_id)
    if device and device.user_id == request.mobile_user.id:
        device.active = False
        device.push_token = ''
        request.mobile_token.revoked_at = now()
        db.session.commit()
    return jsonify(ok=True)

@bp.post('/analytics/event')
@mobile_auth
def mobile_analytics_event():
    import json
    from .models import AnalyticsEvent
    data = request.get_json(silent=True) or {}
    name = str(data.get('name', '')).strip()[:100]
    if not name:
        return jsonify(error='event_name_required'), 400
    metadata = data.get('metadata') if isinstance(data.get('metadata'), dict) else {}
    db.session.add(AnalyticsEvent(user_id=request.mobile_user.id, name='mobile.' + name, metadata_json=json.dumps(metadata)[:8000]))
    db.session.commit()
    return jsonify(ok=True)

@bp.get('/config')
def config():
    return jsonify(api_version='v1', minimum_app_version='1.0.0', features={
        'push_notifications': True, 'deep_links': True, 'live_broadcast': True,
        'podcast': True, 'radio': True, 'exchange_zone': True, 'happening': True,
    })


@bp.errorhandler(429)
def too_many(_):
    return jsonify(error='rate_limited', message='Too many requests. Please retry later.'), 429

@bp.get('/.well-known/assetlinks.json')
def assetlinks():
    return send_from_directory(current_app.static_folder, '.well-known/assetlinks.json', mimetype='application/json')

@bp.get('/.well-known/apple-app-site-association')
def apple_association():
    return send_from_directory(current_app.static_folder, '.well-known/apple-app-site-association', mimetype='application/json')

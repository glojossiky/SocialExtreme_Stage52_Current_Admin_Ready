from datetime import timedelta
from flask import Blueprint, jsonify, request
from . import db
from .models import now

bp = Blueprint('mobile_advanced', __name__, url_prefix='/api/v1/mobile')

def _auth():
    from .mobile_api import _bearer, _device_for_token
    raw = _bearer()
    token = _device_for_token(raw) if raw else None
    if not token:
        return None, None
    from .models import User
    user = db.session.get(User, token.user_id)
    if not user or not user.is_active_account:
        return None, None
    return user, token


def _require():
    user, token = _auth()
    if not user:
        return jsonify(error='unauthorized'), 401
    return user, token

@bp.get('/capabilities')
def capabilities():
    return jsonify(api_version='v1', stage=43, capabilities={
        'biometric_app_lock': True,
        'secure_device_sessions': True,
        'offline_sync': True,
        'background_sync': True,
        'background_uploads': True,
        'media_session_controls': True,
        'picture_in_picture': True,
        'share_sheet': True,
        'deep_links': True,
        'notification_actions': True,
        'live_reconnect': True,
    })

@bp.get('/sync')
def sync():
    result = _require()
    if isinstance(result, tuple) and len(result) == 2 and hasattr(result[0], 'json'):
        return result
    user, token = result
    from .models import Notification, Post
    since = request.args.get('since')
    notifications = Notification.query.filter_by(user_id=user.id)
    posts = Post.query.filter_by(author_id=user.id)
    if since:
        try:
            from datetime import datetime
            stamp = datetime.fromisoformat(since.replace('Z','+00:00'))
            notifications = notifications.filter(Notification.created_at > stamp)
            posts = posts.filter(Post.created_at > stamp)
        except ValueError:
            return jsonify(error='invalid_since'), 400
    ns = notifications.order_by(Notification.created_at.asc()).limit(100).all()
    ps = posts.order_by(Post.created_at.asc()).limit(100).all()
    server_time = now()
    return jsonify(server_time=server_time.isoformat(), cursor=server_time.isoformat(), notifications=[
        {'id': n.id, 'kind': n.kind, 'message': n.message, 'read': bool(n.is_read), 'created_at': n.created_at.isoformat()}
        for n in ns
    ], own_posts=[
        {'id': p.id, 'body': p.body, 'media_type': p.media_type, 'media_url': p.media_url, 'created_at': p.created_at.isoformat()}
        for p in ps
    ])

@bp.get('/device/security')
def device_security():
    result = _require()
    if isinstance(result, tuple) and len(result) == 2 and hasattr(result[0], 'json'):
        return result
    user, token = result
    from .models import MobileDevice
    device = db.session.get(MobileDevice, token.device_id)
    return jsonify(device_id=device.id, platform=device.platform, app_version=device.app_version,
                   active=bool(device.active), last_seen_at=device.last_seen_at.isoformat() if device.last_seen_at else None,
                   biometric_lock_supported=True, server_session_expires_at=token.refresh_expires_at.isoformat())

@bp.post('/device/heartbeat')
def heartbeat():
    result = _require()
    if isinstance(result, tuple) and len(result) == 2 and hasattr(result[0], 'json'):
        return result
    user, token = result
    from .models import MobileDevice
    device = db.session.get(MobileDevice, token.device_id)
    if device and device.user_id == user.id:
        device.last_seen_at = now(); device.active = True
        db.session.commit()
    return jsonify(ok=True, server_time=now().isoformat())

"""Stage 33 mobile real-time authentication helpers.

The browser Socket.IO channel uses Flask-Login cookies. Native apps instead pass the
short-lived Stage 30 bearer access token in Socket.IO's auth payload. This module
keeps that token validation on the server and does not expose refresh tokens.
"""
from .mobile_api import _device_for_token
from . import db
from .models import User


def authenticate_mobile_socket(auth):
    if not isinstance(auth, dict):
        return None
    raw = str(auth.get("access_token", "")).strip()
    if not raw:
        return None
    token = _device_for_token(raw)
    if not token:
        return None
    user = db.session.get(User, token.user_id)
    if not user or not user.is_active_account:
        return None
    return user

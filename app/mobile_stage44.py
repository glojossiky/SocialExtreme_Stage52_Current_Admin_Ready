from flask import Blueprint, jsonify, request
from . import db
from .mobile_api import mobile_auth
from .models import Post, Notification, now

bp = Blueprint('mobile_stage44', __name__, url_prefix='/api/v1/mobile')

@bp.get('/dashboard')
@mobile_auth
def dashboard():
    limit = min(max(int(request.args.get('limit', 10)), 1), 20)
    posts = Post.query.filter(Post.visibility == 'public').order_by(Post.id.desc()).limit(limit).all()
    notes = Notification.query.filter_by(user_id=request.mobile_user.id).order_by(Notification.created_at.desc()).limit(10).all()
    return jsonify(server_time=now().isoformat(),
        feed=[{'id': p.id, 'username': p.user.username, 'display_name': p.user.display_name,
               'body': p.body, 'media_type': p.media_type, 'media_url': p.media_url,
               'created_at': p.created_at.isoformat(), 'likes': len(p.reactions), 'comments': len(p.comments)} for p in posts],
        notifications=[{'id': n.id, 'kind': n.kind, 'message': n.message, 'read': bool(n.is_read),
                        'created_at': n.created_at.isoformat()} for n in notes],
        unread_notifications=sum(1 for n in notes if not n.is_read),
        sections=['home','discover','messages','notifications','exchange','happening','podcast','radio','live','creator','profile'])

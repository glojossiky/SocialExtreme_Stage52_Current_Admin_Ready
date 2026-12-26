from flask import Blueprint, jsonify, request
from . import db
from .models import Post, Reaction, Comment, Notification, User, Event, EventAttendee, now
from .mobile_api import mobile_auth

bp = Blueprint('mobile_stage45', __name__, url_prefix='/api/v1/mobile')


def _post_payload(p):
    return {'id': p.id, 'username': p.user.username, 'display_name': p.user.display_name,
            'body': p.body, 'media_type': p.media_type, 'media_url': p.media_url,
            'visibility': p.visibility, 'created_at': p.created_at.isoformat(),
            'likes': len(p.reactions), 'comments': len(p.comments)}


@bp.post('/posts')
@mobile_auth
def create_post():
    data = request.get_json(silent=True) or {}
    body = str(data.get('body', '')).strip()[:5000]
    media_url = str(data.get('media_url', '')).strip()[:1000]
    media_type = str(data.get('media_type', 'text')).strip().lower()
    visibility = str(data.get('visibility', 'public')).strip().lower()
    if media_type not in ('text', 'image', 'video', 'audio', 'reel', 'podcast'):
        return jsonify(error='invalid_media_type'), 400
    if visibility not in ('public', 'followers', 'only_me'):
        return jsonify(error='invalid_visibility'), 400
    if not body and not media_url:
        return jsonify(error='content_required'), 400
    p = Post(user_id=request.mobile_user.id, body=body, media_url=media_url,
             media_type=media_type, visibility=visibility)
    db.session.add(p)
    db.session.commit()
    return jsonify(post=_post_payload(p)), 201


@bp.post('/posts/<int:post_id>/like')
@mobile_auth
def toggle_like(post_id):
    p = db.session.get(Post, post_id)
    if not p:
        return jsonify(error='not_found'), 404
    reaction = Reaction.query.filter_by(user_id=request.mobile_user.id, post_id=p.id).first()
    if reaction:
        db.session.delete(reaction); liked = False
    else:
        db.session.add(Reaction(user_id=request.mobile_user.id, post_id=p.id, reaction_type='like')); liked = True
    db.session.commit()
    return jsonify(liked=liked, likes=len(p.reactions))


@bp.post('/posts/<int:post_id>/comments')
@mobile_auth
def comment(post_id):
    p = db.session.get(Post, post_id)
    if not p:
        return jsonify(error='not_found'), 404
    if not p.allow_comments:
        return jsonify(error='comments_disabled'), 403
    data = request.get_json(silent=True) or {}
    body = str(data.get('body', '')).strip()[:1000]
    if not body:
        return jsonify(error='comment_required'), 400
    c = Comment(user_id=request.mobile_user.id, post_id=p.id, body=body)
    db.session.add(c)
    db.session.commit()
    return jsonify(comment={'id': c.id, 'body': c.body, 'username': request.mobile_user.username,
                            'created_at': c.created_at.isoformat()}), 201


@bp.post('/notifications/read')
@mobile_auth
def read_notification():
    data = request.get_json(silent=True) or {}
    notification_id = data.get('id')
    if notification_id is None:
        Notification.query.filter_by(user_id=request.mobile_user.id, is_read=False).update({'is_read': True})
    else:
        n = db.session.get(Notification, int(notification_id))
        if not n or n.user_id != request.mobile_user.id:
            return jsonify(error='not_found'), 404
        n.is_read = True
    db.session.commit()
    return jsonify(ok=True)


@bp.get('/search')
@mobile_auth
def search():
    q = str(request.args.get('q', '')).strip()[:80]
    if len(q) < 2:
        return jsonify(users=[], posts=[], events=[])
    users = User.query.filter(User.is_active_account.is_(True),
                              (User.username.ilike(f'%{q}%')) | (User.display_name.ilike(f'%{q}%'))).limit(10).all()
    posts = Post.query.filter(Post.visibility == 'public', Post.body.ilike(f'%{q}%')).order_by(Post.id.desc()).limit(10).all()
    events = Event.query.filter(Event.status == 'published', Event.title.ilike(f'%{q}%')).order_by(Event.starts_at.asc()).limit(10).all()
    return jsonify(users=[{'id': u.id, 'username': u.username, 'display_name': u.display_name} for u in users],
                   posts=[_post_payload(p) for p in posts],
                   events=[{'id': e.id, 'title': e.title, 'starts_at': e.starts_at.isoformat(), 'location': e.location} for e in events])


@bp.get('/profile/<username>')
@mobile_auth
def profile(username):
    u = User.query.filter_by(username=username.lower()).first()
    if not u or not u.is_active_account:
        return jsonify(error='not_found'), 404
    return jsonify(user={'id': u.id, 'username': u.username, 'display_name': u.display_name,
                         'avatar_url': u.avatar_url, 'role': u.role,
                         'followers': len(u.follows_in), 'following': len(u.follows_out)})


@bp.get('/events')
@mobile_auth
def events():
    rows = Event.query.filter(Event.status == 'published', Event.starts_at >= now()).order_by(Event.starts_at.asc()).limit(30).all()
    return jsonify(items=[{'id': e.id, 'title': e.title, 'description': e.description,
                           'starts_at': e.starts_at.isoformat(), 'ends_at': e.ends_at.isoformat() if e.ends_at else None,
                           'location': e.location, 'location_type': e.location_type,
                           'category': e.category} for e in rows])


@bp.post('/events/<int:event_id>/rsvp')
@mobile_auth
def rsvp(event_id):
    e = db.session.get(Event, event_id)
    if not e or e.status != 'published':
        return jsonify(error='not_found'), 404
    data = request.get_json(silent=True) or {}
    status = str(data.get('status', 'going')).lower()
    if status not in ('going', 'interested', 'cancelled'):
        return jsonify(error='invalid_status'), 400
    a = EventAttendee.query.filter_by(event_id=e.id, user_id=request.mobile_user.id).first()
    if a: a.status = status; a.updated_at = now()
    else: db.session.add(EventAttendee(event_id=e.id, user_id=request.mobile_user.id, status=status))
    db.session.commit()
    return jsonify(ok=True, event_id=e.id, status=status)

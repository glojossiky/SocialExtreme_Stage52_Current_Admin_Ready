from flask import Blueprint,jsonify,request
from flask_login import login_required,current_user
from .models import Notification, User, Post, Story, now
from . import db
bp=Blueprint('api',__name__,url_prefix='/api')
@bp.get('/health')
def health(): return jsonify(service='Social Extreme',stage=11,status='ok')
@bp.get('/me')
@login_required
def me(): return jsonify(id=current_user.id,username=current_user.username,display_name=current_user.display_name,followers=len(current_user.follows_in),following=len(current_user.follows_out))
@bp.get('/notifications')
@login_required
def notifications(): return jsonify([{'id':n.id,'kind':n.kind,'message':n.message,'read':n.is_read,'created_at':n.created_at.isoformat()} for n in Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(50)])
@bp.post('/notifications/read-all')
@login_required
def read_notifications(): Notification.query.filter_by(user_id=current_user.id,is_read=False).update({'is_read':True}); db.session.commit(); return jsonify(status='ok')
@bp.get('/users')
@login_required
def users():
    q=request.args.get('q','').strip(); rows=User.query.filter(User.is_active_account.is_(True),User.username.ilike(f'%{q}%')).limit(20).all() if q else []
    return jsonify([{'id':u.id,'username':u.username,'display_name':u.display_name} for u in rows])
@bp.get('/posts')
@login_required
def posts():
    rows=Post.query.filter_by(visibility='public').order_by(Post.created_at.desc()).limit(30).all()
    return jsonify([{'id':p.id,'username':p.user.username,'body':p.body,'media_type':p.media_type,'media_url':p.media_url,'likes':len(p.reactions),'comments':len(p.comments)} for p in rows])
@bp.get('/stories')
@login_required
def stories():
    rows=Story.query.filter(Story.expires_at>now()).order_by(Story.created_at.desc()).limit(50).all()
    return jsonify([{'id':s.id,'username':s.user.username,'caption':s.caption,'media_url':f'/media/file/{s.media.stored_name}','media_type':s.media.media_type,'expires_at':s.expires_at.isoformat()} for s in rows])

@bp.get('/events')
@login_required
def events():
    from .models import Event, EventAttendee
    q=request.args.get('q','').strip()
    query=Event.query.filter(Event.status=='published', Event.starts_at>=now())
    if q:
        query=query.filter(Event.title.ilike(f'%{q}%'))
    rows=query.order_by(Event.starts_at.asc()).limit(50).all()
    return jsonify([{'id':e.id,'title':e.title,'description':e.description,'starts_at':e.starts_at.isoformat(),'ends_at':e.ends_at.isoformat() if e.ends_at else None,'location':e.location,'location_type':e.location_type,'category':e.category,'capacity':e.capacity,'going':EventAttendee.query.filter_by(event_id=e.id,status='going').count()} for e in rows])

@bp.get('/events/<int:event_id>')
@login_required
def event_detail(event_id):
    from .models import Event, EventAttendee
    e=db.session.get(Event,event_id)
    if not e: return jsonify(error='not_found'),404
    mine=EventAttendee.query.filter_by(event_id=e.id,user_id=current_user.id).first()
    return jsonify(id=e.id,title=e.title,description=e.description,starts_at=e.starts_at.isoformat(),ends_at=e.ends_at.isoformat() if e.ends_at else None,location=e.location,location_type=e.location_type,online_url=e.online_url,category=e.category,capacity=e.capacity,status=e.status,going=EventAttendee.query.filter_by(event_id=e.id,status='going').count(),my_status=mine.status if mine else None)

@bp.post('/events/<int:event_id>/rsvp')
@login_required
def event_rsvp(event_id):
    from .models import Event, EventAttendee
    e=db.session.get(Event,event_id)
    if not e: return jsonify(error='not_found'),404
    status=request.json.get('status','going') if request.is_json else request.form.get('status','going')
    if status not in ('going','interested','cancelled'): return jsonify(error='invalid_status'),400
    a=EventAttendee.query.filter_by(event_id=e.id,user_id=current_user.id).first()
    if status=='going' and not a and e.capacity and EventAttendee.query.filter_by(event_id=e.id,status='going').count()>=e.capacity:
        return jsonify(error='capacity_reached'),409
    if a: a.status=status; a.updated_at=now()
    else: db.session.add(EventAttendee(event_id=e.id,user_id=current_user.id,status=status))
    db.session.commit()
    return jsonify(status=status,event_id=e.id)

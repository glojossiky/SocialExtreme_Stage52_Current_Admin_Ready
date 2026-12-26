import json
from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_, desc
from . import db
from .models import Event, EventAttendee, Notification, AnalyticsEvent, now

bp=Blueprint('events', __name__, url_prefix='/happening')

def parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    except ValueError:
        return None

def log(name, **data):
    db.session.add(AnalyticsEvent(user_id=current_user.id, name=name, metadata_json=json.dumps(data)))

def notify(user_id, kind, message):
    if user_id != current_user.id:
        db.session.add(Notification(user_id=user_id, kind=kind, message=message))

@bp.get('/')
@login_required
def index():
    q=request.args.get('q','').strip()
    category=request.args.get('category','').strip()
    query=Event.query.filter(Event.status=='published', Event.starts_at >= now())
    if q:
        query=query.filter(or_(Event.title.ilike(f'%{q}%'), Event.description.ilike(f'%{q}%'), Event.location.ilike(f'%{q}%')))
    if category:
        query=query.filter(Event.category==category)
    events=query.order_by(Event.starts_at.asc()).limit(100).all()
    categories=[x[0] for x in db.session.query(Event.category).filter(Event.status=='published').distinct().order_by(Event.category).all()]
    mine={a.event_id:a.status for a in EventAttendee.query.filter_by(user_id=current_user.id).all()}
    return render_template('events.html', events=events, categories=categories, mine=mine, q=q, category=category)

@bp.route('/create', methods=['GET','POST'])
@login_required
def create():
    if request.method=='POST':
        title=request.form.get('title','').strip()
        description=request.form.get('description','').strip()
        starts=parse_dt(request.form.get('starts_at',''))
        ends=parse_dt(request.form.get('ends_at',''))
        location=request.form.get('location','').strip()
        location_type=request.form.get('location_type','physical')
        online_url=request.form.get('online_url','').strip()
        category=request.form.get('category','General').strip()[:80] or 'General'
        cover_url=request.form.get('cover_url','').strip()
        try: capacity=int(request.form.get('capacity','')) if request.form.get('capacity','').strip() else None
        except ValueError: capacity=None
        if not title or not starts:
            flash('Event title and a valid start date/time are required.','error')
            return render_template('event_form.html', event=None)
        if ends and ends <= starts:
            flash('End time must be after the start time.','error')
            return render_template('event_form.html', event=None)
        if location_type not in ('physical','online','hybrid'):
            location_type='physical'
        if capacity is not None and capacity < 1:
            capacity=None
        e=Event(organizer_id=current_user.id,title=title[:200],description=description[:10000],starts_at=starts,ends_at=ends,location=location[:300],location_type=location_type,online_url=online_url[:1000],category=category,capacity=capacity,cover_url=cover_url[:1000])
        db.session.add(e); db.session.flush()
        db.session.add(EventAttendee(event_id=e.id,user_id=current_user.id,status='going'))
        log('event_created',event_id=e.id,category=e.category)
        db.session.commit(); flash('Your Happening event has been published.','success')
        return redirect(url_for('events.detail',event_id=e.id))
    return render_template('event_form.html', event=None)

@bp.get('/<int:event_id>')
@login_required
def detail(event_id):
    e=db.session.get(Event,event_id) or abort(404)
    attendee=EventAttendee.query.filter_by(event_id=e.id,user_id=current_user.id).first()
    going=EventAttendee.query.filter_by(event_id=e.id,status='going').count()
    log('event_view',event_id=e.id)
    db.session.commit()
    return render_template('event_detail.html', event=e, attendee=attendee, going=going)

@bp.post('/<int:event_id>/rsvp')
@login_required
def rsvp(event_id):
    e=db.session.get(Event,event_id) or abort(404)
    status=request.form.get('status','going')
    if status not in ('going','interested','cancelled'):
        status='going'
    a=EventAttendee.query.filter_by(event_id=e.id,user_id=current_user.id).first()
    going=EventAttendee.query.filter_by(event_id=e.id,status='going').count()
    if status=='going' and e.capacity and not a and going >= e.capacity:
        flash('This event has reached its attendance capacity.','error')
        return redirect(url_for('events.detail',event_id=e.id))
    if a:
        a.status=status; a.updated_at=now()
    else:
        a=EventAttendee(event_id=e.id,user_id=current_user.id,status=status); db.session.add(a)
    if status in ('going','interested'):
        notify(e.organizer_id,'event_rsvp',f'@{current_user.username} is {status} for your Happening: {e.title}.')
        log('event_rsvp',event_id=e.id,status=status)
    else:
        log('event_rsvp_cancelled',event_id=e.id)
    db.session.commit(); flash('Your event response was updated.','success')
    return redirect(url_for('events.detail',event_id=e.id))

@bp.post('/<int:event_id>/cancel')
@login_required
def cancel(event_id):
    e=db.session.get(Event,event_id) or abort(404)
    if e.organizer_id != current_user.id: abort(403)
    e.status='cancelled'; e.updated_at=now()
    for a in e.attendees:
        if a.user_id != current_user.id and a.status in ('going','interested'):
            notify(a.user_id,'event_cancelled',f'The Happening "{e.title}" has been cancelled by the organizer.')
    log('event_cancelled',event_id=e.id)
    db.session.commit(); flash('Event cancelled.','success')
    return redirect(url_for('events.detail',event_id=e.id))

@bp.get('/<int:event_id>/attendees')
@login_required
def attendees(event_id):
    e=db.session.get(Event,event_id) or abort(404)
    rows=EventAttendee.query.filter_by(event_id=e.id).order_by(EventAttendee.created_at.asc()).all()
    return render_template('event_attendees.html', event=e, attendees=rows)

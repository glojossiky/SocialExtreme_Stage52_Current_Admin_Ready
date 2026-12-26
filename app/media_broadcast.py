from datetime import datetime, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_, desc
from . import db
from .models import (PodcastSeries, PodcastEpisode, PodcastSubscription, PodcastPlay, RadioStation,
    RadioProgramme, RadioSchedule, RadioBroadcast, RadioListener, RadioStationFollow, MediaFollow,
    Notification, AnalyticsEvent, User, Follow, Post, Reaction, Comment, now)

bp=Blueprint('media_broadcast', __name__, url_prefix='/media')

def event(name, **data):
    db.session.add(AnalyticsEvent(user_id=current_user.id, name=name, metadata_json=__import__('json').dumps(data)))

def notify(uid, kind, message):
    if uid != current_user.id:
        db.session.add(Notification(user_id=uid, kind=kind, message=message))

@bp.get('/')
@login_required
def hub():
    podcasts=PodcastSeries.query.filter_by(status='published').order_by(desc(PodcastSeries.created_at)).limit(12).all()
    episodes=PodcastEpisode.query.filter_by(status='published').order_by(desc(PodcastEpisode.published_at)).limit(12).all()
    stations=RadioStation.query.filter_by(status='active').order_by(desc(RadioStation.created_at)).limit(12).all()
    live=RadioBroadcast.query.filter_by(status='live').order_by(desc(RadioBroadcast.started_at)).limit(12).all()
    event('media_hub_view', podcasts=len(podcasts), stations=len(stations), live=len(live))
    db.session.commit()
    return render_template('media_hub.html', podcasts=podcasts, episodes=episodes, stations=stations, live=live)

@bp.route('/podcasts/create', methods=['GET','POST'])
@login_required
def create_podcast():
    if request.method=='POST':
        title=request.form.get('title','').strip()[:200]
        if not title:
            flash('Podcast title is required.','error'); return redirect(url_for('media_broadcast.create_podcast'))
        series=PodcastSeries(owner_id=current_user.id,title=title,description=request.form.get('description','').strip()[:5000],cover_url=request.form.get('cover_url','').strip()[:1000],category=request.form.get('category','General').strip()[:80] or 'General')
        db.session.add(series); db.session.commit(); flash('Podcast series created.','success'); return redirect(url_for('media_broadcast.podcast_detail',series_id=series.id))
    return render_template('podcast_form.html')

@bp.get('/podcasts/<int:series_id>')
@login_required
def podcast_detail(series_id):
    series=db.session.get(PodcastSeries,series_id) or abort(404)
    return render_template('podcast_detail.html',series=series)

@bp.post('/podcasts/<int:series_id>/episode')
@login_required
def add_episode(series_id):
    series=db.session.get(PodcastSeries,series_id) or abort(404)
    if series.owner_id != current_user.id: abort(403)
    title=request.form.get('title','').strip()[:200]; audio=request.form.get('audio_url','').strip()[:1000]
    if not title or not audio:
        flash('Episode title and audio URL are required.','error'); return redirect(url_for('media_broadcast.podcast_detail',series_id=series.id))
    last=PodcastEpisode.query.filter_by(series_id=series.id).order_by(desc(PodcastEpisode.episode_number)).first()
    ep=PodcastEpisode(series_id=series.id,title=title,description=request.form.get('description','').strip()[:5000],audio_url=audio,cover_url=request.form.get('cover_url','').strip()[:1000],episode_number=(last.episode_number+1 if last else 1))
    db.session.add(ep); db.session.commit(); flash('Podcast episode published.','success'); return redirect(url_for('media_broadcast.podcast_detail',series_id=series.id))

@bp.post('/podcasts/<int:series_id>/subscribe')
@login_required
def subscribe_podcast(series_id):
    series=db.session.get(PodcastSeries,series_id) or abort(404)
    row=PodcastSubscription.query.filter_by(series_id=series.id,user_id=current_user.id).first()
    if row: db.session.delete(row); flash('Podcast subscription removed.','success')
    else: db.session.add(PodcastSubscription(series_id=series.id,user_id=current_user.id)); notify(series.owner_id,'podcast_subscription',f'@{current_user.username} subscribed to your podcast.')
    db.session.commit(); return redirect(request.referrer or url_for('media_broadcast.podcast_detail',series_id=series.id))

@bp.post('/podcasts/episode/<int:episode_id>/play')
@login_required
def play_episode(episode_id):
    ep=db.session.get(PodcastEpisode,episode_id) or abort(404)
    seconds=float(request.form.get('seconds_played','0') or 0)
    completed=request.form.get('completed')=='1'
    db.session.add(PodcastPlay(episode_id=ep.id,user_id=current_user.id,seconds_played=max(0,min(seconds,86400)),completed=completed))
    event('podcast_play',episode_id=ep.id,seconds_played=seconds,completed=completed); db.session.commit()
    return redirect(request.referrer or url_for('media_broadcast.podcast_detail',series_id=ep.series_id))

@bp.route('/radio/stations/create', methods=['GET','POST'])
@login_required
def create_station():
    if request.method=='POST':
        name=request.form.get('name','').strip()[:200]
        slug=request.form.get('slug','').strip().lower().replace(' ','-')[:220]
        if not name or not slug: flash('Station name and slug are required.','error'); return redirect(url_for('media_broadcast.create_station'))
        if RadioStation.query.filter_by(slug=slug).first(): flash('That station slug is already in use.','error'); return redirect(url_for('media_broadcast.create_station'))
        station=RadioStation(owner_id=current_user.id,name=name,slug=slug,description=request.form.get('description','').strip()[:5000],logo_url=request.form.get('logo_url','').strip()[:1000],category=request.form.get('category','General').strip()[:80] or 'General',stream_url=request.form.get('stream_url','').strip()[:1000])
        db.session.add(station); db.session.commit(); flash('Radio station created.','success'); return redirect(url_for('media_broadcast.station_detail',slug=station.slug))
    return render_template('station_form.html')

@bp.get('/radio/<slug>')
@login_required
def station_detail(slug):
    station=RadioStation.query.filter_by(slug=slug).first_or_404()
    live=RadioBroadcast.query.filter_by(station_id=station.id,status='live').order_by(desc(RadioBroadcast.started_at)).first()
    programmes=RadioProgramme.query.filter_by(station_id=station.id).order_by(RadioProgramme.created_at.desc()).limit(20).all()
    schedules=RadioSchedule.query.filter_by(station_id=station.id).order_by(RadioSchedule.starts_at.asc()).limit(20).all()
    following=RadioStationFollow.query.filter_by(station_id=station.id,user_id=current_user.id).first() is not None
    return render_template('station_detail.html',station=station,live=live,programmes=programmes,schedules=schedules,following=following)

@bp.post('/radio/<int:station_id>/follow')
@login_required
def follow_station(station_id):
    station=db.session.get(RadioStation,station_id) or abort(404)
    row=RadioStationFollow.query.filter_by(station_id=station.id,user_id=current_user.id).first()
    if row: db.session.delete(row)
    else: db.session.add(RadioStationFollow(station_id=station.id,user_id=current_user.id)); notify(station.owner_id,'radio_follow',f'@{current_user.username} followed your radio station.')
    db.session.commit(); return redirect(request.referrer or url_for('media_broadcast.station_detail',slug=station.slug))

@bp.post('/radio/<int:station_id>/go-live')
@login_required
def go_live(station_id):
    station=db.session.get(RadioStation,station_id) or abort(404)
    if station.owner_id != current_user.id: abort(403)
    active=RadioBroadcast.query.filter_by(station_id=station.id,status='live').first()
    if active: flash('This station is already live.','error'); return redirect(url_for('media_broadcast.station_detail',slug=station.slug))
    b=RadioBroadcast(station_id=station.id,title=request.form.get('title','Live Radio').strip()[:200] or 'Live Radio',description=request.form.get('description','').strip()[:5000],stream_url=request.form.get('stream_url',station.stream_url).strip()[:1000],status='live')
    db.session.add(b); db.session.flush(); event('radio_broadcast_started',broadcast_id=b.id,station_id=station.id)
    followers=RadioStationFollow.query.filter_by(station_id=station.id).all()
    for f in followers: notify(f.user_id,'radio_live',f'{station.name} is live now: {b.title}')
    db.session.commit(); flash('Live radio broadcast started.','success'); return redirect(url_for('media_broadcast.broadcast',broadcast_id=b.id))

@bp.post('/radio/broadcast/<int:broadcast_id>/stop')
@login_required
def stop_broadcast(broadcast_id):
    b=db.session.get(RadioBroadcast,broadcast_id) or abort(404)
    if b.station.owner_id != current_user.id: abort(403)
    b.status='ended'; b.ended_at=now(); event('radio_broadcast_stopped',broadcast_id=b.id); db.session.commit(); flash('Radio broadcast ended.','success'); return redirect(url_for('media_broadcast.station_detail',slug=b.station.slug))

@bp.get('/radio/broadcast/<int:broadcast_id>')
@login_required
def broadcast(broadcast_id):
    b=db.session.get(RadioBroadcast,broadcast_id) or abort(404)
    if b.status=='live':
        listener=RadioListener.query.filter_by(broadcast_id=b.id,user_id=current_user.id,left_at=None).first()
        if not listener:
            db.session.add(RadioListener(broadcast_id=b.id,user_id=current_user.id)); b.listener_count += 1
            event('radio_listen_start',broadcast_id=b.id)
            db.session.commit()
    return render_template('radio_broadcast.html',broadcast=b)

@bp.get('/feed')
@login_required
def feed():
    mode=request.args.get('mode','for_you')
    followed={x.following_id for x in current_user.follows_out}
    audience={current_user.id}|followed
    posts=Post.query.filter(or_(Post.visibility=='public', (Post.visibility=='followers') & Post.user_id.in_(audience), Post.user_id==current_user.id)).order_by(desc(Post.created_at)).limit(100).all()
    # Ranking signals: engagement, freshness, relationship, and content diversity.
    def score(p):
        age=max((datetime.now(timezone.utc)-p.created_at.replace(tzinfo=timezone.utc) if p.created_at.tzinfo is None else datetime.now(timezone.utc)-p.created_at).total_seconds()/3600,0.05)
        engagement=len(p.reactions)*2+len(p.comments)*3+len(p.shares)*4+len(p.bookmarks)
        relationship=5 if p.user_id in followed else (2 if p.user_id==current_user.id else 0)
        freshness=max(0,48-age)*0.18
        return engagement+relationship+freshness
    ranked=sorted(posts,key=score,reverse=True)
    if mode=='following': ranked=sorted(posts,key=lambda p:p.created_at,reverse=True)
    podcasts=PodcastEpisode.query.filter_by(status='published').order_by(desc(PodcastEpisode.published_at)).limit(8).all()
    live=RadioBroadcast.query.filter_by(status='live').order_by(desc(RadioBroadcast.started_at)).limit(8).all()
    event('for_you_feed_view',mode=mode,posts=len(ranked)); db.session.commit()
    return render_template('advanced_feed.html',posts=ranked,podcasts=podcasts,live=live,mode=mode)

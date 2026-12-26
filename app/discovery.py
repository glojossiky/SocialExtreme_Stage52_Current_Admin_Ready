import json, math
from datetime import timedelta
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import desc, or_
from . import db
from .models import (Post, Reaction, Comment, PostBookmark, PostShare, Follow, Hashtag, PostHashtag,
    Community, CommunityMember, OrganisationalHub, OrganisationalHubMember, Listing, Event,
    PodcastEpisode, PodcastSeries, PodcastPlay, PodcastSubscription, RadioStation, RadioStationFollow,
    RadioBroadcast, LiveBroadcastSession, DiscoveryPreference, DiscoveryEvent, RecommendationImpression,
    TrendingTopic, AnalyticsEvent, now)

bp=Blueprint('discovery',__name__,url_prefix='/discover')
CONTENT_TYPES=('post','podcast','radio','live_video','live_radio','community','hub','listing','event')

def pref_for_user():
    p=DiscoveryPreference.query.filter_by(user_id=current_user.id).first()
    if not p:
        p=DiscoveryPreference(user_id=current_user.id,preferred_types_json='{}',preferred_topics_json='{}')
        db.session.add(p); db.session.flush()
    return p

def _json(s):
    try:return json.loads(s or '{}')
    except Exception:return {}

def _engagement(post):
    return len(post.reactions)*2.0 + len(post.comments)*3.0 + len(post.shares)*2.5 + len(post.bookmarks)*1.5

def _post_score(p, following_ids, topics):
    age=max(0,(now()-p.created_at).total_seconds()/3600) if p.created_at else 999
    freshness=max(0,24-age)*0.9
    relation=8 if p.user_id in following_ids else (3 if p.user_id==current_user.id else 0)
    tag_bonus=0
    for link in getattr(p,'hashtag_links',[]):
        if link.hashtag.name in topics: tag_bonus += 4*float(topics.get(link.hashtag.name,1))
    return _engagement(p)+freshness+relation+tag_bonus

def build_items(limit=40):
    following={x.following_id for x in current_user.follows_out}
    pref=pref_for_user(); type_weights=_json(pref.preferred_types_json); topics=_json(pref.preferred_topics_json)
    items=[]
    # Public posts + followed-user content.
    posts=Post.query.filter(or_(Post.visibility=='public',Post.user_id==current_user.id,Post.user_id.in_(following or {-1}))).order_by(desc(Post.created_at)).limit(120).all()
    for p in posts:
        if p.visibility=='only_me' and p.user_id!=current_user.id: continue
        score=_post_score(p,following,topics)+float(type_weights.get('post',0))*2
        reason='From someone you follow' if p.user_id in following else ('Matches your topics' if topics else 'Fresh from Social Extreme')
        items.append(dict(type='post',id=p.id,score=score,reason=reason,obj=p,title=(p.body or p.media_type.title())[:110],subtitle=f'@{p.user.username} · {p.media_type}'))
    # Podcasts.
    eps=PodcastEpisode.query.order_by(desc(PodcastEpisode.created_at)).limit(40).all()
    subscribed={x.series_id for x in PodcastSubscription.query.filter_by(user_id=current_user.id).all()}
    for e in eps:
        score=10 + (8 if e.series_id in subscribed else 0) + float(type_weights.get('podcast',0))*2
        score += max(0,14-(now()-e.created_at).total_seconds()/86400)
        items.append(dict(type='podcast',id=e.id,score=score,reason='Podcast you follow' if e.series_id in subscribed else 'New podcast episode',obj=e,title=e.title,subtitle=f'Podcast · {e.series.title if e.series else "Series"}'))
    # Radio stations and live radio.
    followed_stations={x.station_id for x in RadioStationFollow.query.filter_by(user_id=current_user.id).all()}
    for s in RadioStation.query.order_by(desc(RadioStation.created_at)).limit(25).all():
        live=RadioBroadcast.query.filter_by(station_id=s.id,status='live').first()
        score=9+(10 if s.id in followed_stations else 0)+(15 if live else 0)+float(type_weights.get('radio',0))*2
        items.append(dict(type='radio',id=s.id,score=score,reason='Live radio' if live else 'Radio station for you',obj=s,title=s.name,subtitle=f'Radio · {s.category}'))
    # Live video/radio broadcasts.
    for b in LiveBroadcastSession.query.filter_by(status='live').order_by(desc(LiveBroadcastSession.started_at)).limit(30).all():
        score=22+min(b.viewer_count or 0,100)/10+float(type_weights.get('live_video' if b.broadcast_type=='video' else 'live_radio',0))*2
        items.append(dict(type='live_video' if b.broadcast_type=='video' else 'live_radio',id=b.id,score=score,reason='Live now',obj=b,title=b.title,subtitle=f'Live {b.broadcast_type} · {b.viewer_count or 0} viewers'))
    # Discovery objects.
    for c in Community.query.order_by(desc(Community.created_at)).limit(20).all():
        member=CommunityMember.query.filter_by(community_id=c.id,user_id=current_user.id).first()
        score=6+(7 if member else 0)+float(type_weights.get('community',0))*2
        items.append(dict(type='community',id=c.id,score=score,reason='Community you may like' if not member else 'Your community',obj=c,title=c.name,subtitle='Community'))
    for h in OrganisationalHub.query.order_by(desc(OrganisationalHub.created_at)).limit(20).all():
        member=OrganisationalHubMember.query.filter_by(hub_id=h.id,user_id=current_user.id).first()
        score=5+(7 if member else 0)+float(type_weights.get('hub',0))*2
        items.append(dict(type='hub',id=h.id,score=score,reason='Organisation to discover',obj=h,title=h.name,subtitle='Organisational Hub'))
    for l in Listing.query.filter_by(status='active').order_by(desc(Listing.created_at)).limit(30).all():
        score=5+float(type_weights.get('listing',0))*2+max(0,10-(now()-l.created_at).total_seconds()/86400)
        items.append(dict(type='listing',id=l.id,score=score,reason='New in Exchange Zone',obj=l,title=l.title,subtitle='Exchange Zone'))
    for e in Event.query.filter(Event.status=='published',Event.starts_at>=now()).order_by(Event.starts_at.asc()).limit(30).all():
        hours=max(0,(e.starts_at-now()).total_seconds()/3600)
        score=8+max(0,48-hours)/4+float(type_weights.get('event',0))*2
        items.append(dict(type='event',id=e.id,score=score,reason='Happening soon',obj=e,title=e.title,subtitle=f'Happening · {e.category}'))
    # Diversity + deduplication: don't let one source dominate the first screen.
    items.sort(key=lambda x:x['score'],reverse=True)
    chosen=[]; counts={}; seen=set()
    for item in items:
        key=(item['type'],item['id'])
        if key in seen: continue
        if counts.get(item['type'],0)>=8: continue
        chosen.append(item); seen.add(key); counts[item['type']]=counts.get(item['type'],0)+1
        if len(chosen)>=limit: break
    return chosen

def _serialize(item):
    o=item['obj']; d={'type':item['type'],'id':item['id'],'score':round(item['score'],2),'reason':item['reason'],'title':item['title'],'subtitle':item['subtitle']}
    if item['type']=='post': d.update(body=o.body,media_type=o.media_type,media_url=o.media_url,username=o.user.username)
    elif item['type']=='podcast': d.update(series_id=o.series_id,description=getattr(o,'description',''),audio_url=getattr(o,'audio_url',''))
    elif item['type'] in ('live_video','live_radio'): d.update(broadcast_type=o.broadcast_type,playback_url=o.playback_url,viewer_count=o.viewer_count or 0)
    elif item['type']=='radio': d.update(category=o.category)
    elif item['type'] in ('listing',): d.update(amount_minor=o.amount_minor,currency=o.currency)
    elif item['type']=='event': d.update(starts_at=o.starts_at.isoformat(),location=o.location,category=o.category)
    return d

@bp.get('/')
@login_required
def index():
    items=build_items(50)
    for pos,item in enumerate(items,1):
        db.session.add(RecommendationImpression(user_id=current_user.id,target_type=item['type'],target_id=item['id'],score=item['score'],reason=item['reason'],position=pos))
    db.session.add(AnalyticsEvent(user_id=current_user.id,name='discovery_view',metadata_json=json.dumps({'count':len(items)})))
    db.session.commit()
    return render_template('discovery.html',items=items)

@bp.get('/api')
@login_required
def api():
    items=build_items(min(max(request.args.get('limit',50,type=int),1),100))
    return jsonify(items=[_serialize(x) for x in items])

@bp.post('/event')
@login_required
def event():
    data=request.get_json(silent=True) or request.form
    typ=str(data.get('type','')).strip(); target=int(data.get('id',0) or 0); action=str(data.get('action','view')).strip()
    if typ not in CONTENT_TYPES or target<=0 or action not in ('impression','view','like','save','share','skip','open','complete'):
        return jsonify(ok=False,error='Invalid discovery event.'),400
    dwell=max(0,min(int(data.get('dwell_seconds',0) or 0),86400))
    db.session.add(DiscoveryEvent(user_id=current_user.id,target_type=typ,target_id=target,action=action,dwell_seconds=dwell))
    p=pref_for_user(); tw=_json(p.preferred_types_json); topics=_json(p.preferred_topics_json)
    tw[typ]=round(float(tw.get(typ,0))*0.85 + (2 if action in ('like','save','share','complete') else (0.5 if action in ('view','open') else -1)),3)
    if typ=='post' and action in ('like','save','share','complete'):
        post=db.session.get(Post,target)
        if post:
            for link in post.hashtag_links:
                topics[link.hashtag.name]=round(float(topics.get(link.hashtag.name,0))*0.9+1,3)
    p.preferred_types_json=json.dumps(tw); p.preferred_topics_json=json.dumps(topics)
    db.session.commit(); return jsonify(ok=True)

@bp.post('/feedback')
@login_required
def feedback():
    data=request.get_json(silent=True) or request.form
    typ=str(data.get('type','')).strip(); target=int(data.get('id',0) or 0); action=str(data.get('action','skip')).strip()
    if action not in ('skip','not_interested','hide'): return jsonify(ok=False,error='Unsupported feedback.'),400
    db.session.add(DiscoveryEvent(user_id=current_user.id,target_type=typ,target_id=target,action=action))
    p=pref_for_user(); tw=_json(p.preferred_types_json); tw[typ]=float(tw.get(typ,0))-2
    p.preferred_types_json=json.dumps(tw); db.session.commit(); return jsonify(ok=True)

@bp.get('/topics')
@login_required
def topics():
    rows=TrendingTopic.query.order_by(desc(TrendingTopic.score)).limit(30).all()
    return jsonify(topics=[{'topic':x.topic,'score':round(x.score,2),'post_count':x.post_count} for x in rows])

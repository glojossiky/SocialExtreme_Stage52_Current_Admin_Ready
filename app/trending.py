import json
from datetime import timedelta
from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import (Post, PostHashtag, Hashtag, PodcastEpisode, RadioStation,
    LiveBroadcastSession, Community, OrganisationalHub, Listing, Event,
    TrendingEntity, now)

bp=Blueprint('trending',__name__,url_prefix='/trending')

def compute_trends(limit=40):
    cutoff=now()-timedelta(days=7)
    rows=[]
    # Hashtags: recent usage + recent velocity.
    tags=Hashtag.query.order_by(desc(Hashtag.created_at)).limit(300).all()
    for tag in tags:
        links=[x for x in tag.post_links if x.post and x.post.created_at and x.post.created_at>=cutoff]
        if not links: continue
        recent24=sum(1 for x in links if x.post.created_at>=now()-timedelta(hours=24))
        score=len(links)*1.5+recent24*4
        rows.append({'type':'hashtag','id':tag.id,'title':'#'+tag.name,'score':score,'velocity':recent24})
    # Live broadcasts get a strong real-time signal.
    for b in LiveBroadcastSession.query.filter_by(status='live').order_by(desc(LiveBroadcastSession.viewer_count)).limit(20).all():
        score=30+min(b.viewer_count or 0,10000)/20
        rows.append({'type':'live','id':b.id,'title':b.title,'score':score,'velocity':b.viewer_count or 0,'metadata':{'broadcast_type':b.broadcast_type}})
    # Recent media and platform objects.
    for e in PodcastEpisode.query.filter(PodcastEpisode.created_at>=cutoff).order_by(desc(PodcastEpisode.created_at)).limit(30).all():
        age=max(0,(now()-e.created_at).total_seconds()/3600)
        rows.append({'type':'podcast','id':e.id,'title':e.title,'score':20+max(0,168-age)/8,'velocity':max(0,168-age)})
    for s in RadioStation.query.filter(RadioStation.created_at>=cutoff).order_by(desc(RadioStation.created_at)).limit(20).all():
        live=any(b.status=='live' for b in getattr(s,'broadcasts',[])) if hasattr(s,'broadcasts') else False
        rows.append({'type':'radio','id':s.id,'title':s.name,'score':15+(12 if live else 0),'velocity':12 if live else 0,'metadata':{'slug':s.slug}})
    for c in Community.query.filter(Community.created_at>=cutoff).order_by(desc(Community.created_at)).limit(20).all():
        rows.append({'type':'community','id':c.id,'title':c.name,'score':10,'velocity':1})
    for h in OrganisationalHub.query.filter(OrganisationalHub.created_at>=cutoff).order_by(desc(OrganisationalHub.created_at)).limit(20).all():
        rows.append({'type':'hub','id':h.id,'title':h.name,'score':10,'velocity':1})
    for l in Listing.query.filter(Listing.status=='active',Listing.created_at>=cutoff).order_by(desc(Listing.created_at)).limit(20).all():
        rows.append({'type':'listing','id':l.id,'title':l.title,'score':9,'velocity':1})
    for e in Event.query.filter(Event.status=='published',Event.starts_at>=now()).order_by(Event.starts_at.asc()).limit(20).all():
        hours=max(0,(e.starts_at-now()).total_seconds()/3600)
        rows.append({'type':'event','id':e.id,'title':e.title,'score':12+max(0,72-hours)/6,'velocity':max(0,72-hours)})
    rows.sort(key=lambda x:x['score'],reverse=True)
    seen=set(); out=[]
    for r in rows:
        key=(r['type'],r['id'])
        if key in seen: continue
        seen.add(key); out.append(r)
        if len(out)>=limit: break
    return out

def refresh(limit=40):
    rows=compute_trends(limit)
    for r in rows:
        item=TrendingEntity.query.filter_by(entity_type=r['type'],entity_id=r['id']).first()
        if not item:
            item=TrendingEntity(entity_type=r['type'],entity_id=r['id'])
            db.session.add(item)
        item.title=r['title']; item.score=r['score']; item.velocity=r.get('velocity',0); item.metadata_json=json.dumps(r.get('metadata',{})); item.updated_at=now()
    db.session.commit()
    return rows

@bp.get('/')
@login_required
def index():
    rows=refresh(50)
    return render_template('trending.html',items=rows)

@bp.get('/api')
@login_required
def api():
    rows=refresh(min(max(request.args.get('limit',40,type=int),1),100))
    return jsonify(items=rows)

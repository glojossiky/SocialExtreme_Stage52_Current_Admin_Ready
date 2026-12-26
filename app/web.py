import json
from datetime import timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_, desc
from . import db
from .models import Post, Listing, Event, User, Follow, Reaction, Comment, Notification, AnalyticsEvent, Story, Community, OrganisationalHub, Hashtag, PostHashtag, PostMention, PostMedia, PostBookmark, PostShare, PodcastSeries, PodcastEpisode, RadioStation, LiveBroadcastSession, SearchQuery, SearchClick, now
bp=Blueprint('web',__name__)

def log_event(name, **data):
    db.session.add(AnalyticsEvent(user_id=current_user.id,name=name,metadata_json=json.dumps(data)))

def notify(user_id, kind, message):
    if user_id != current_user.id: db.session.add(Notification(user_id=user_id,kind=kind,message=message))

def visible_posts():
    ids=[x.following_id for x in current_user.follows_out]
    audience=[current_user.id]+ids
    return Post.query.filter(
        Post.user_id.in_(audience),
        or_(Post.visibility=='public', Post.user_id==current_user.id, Post.visibility=='followers')
    ).order_by(desc(Post.created_at)).limit(50).all()

def _extract_tags(text):
    import re
    return set(x.lower()[:100] for x in re.findall(r'(?<!\w)#([A-Za-z0-9_]+)', text or ''))

def _extract_mentions(text):
    import re
    return set(x.lower()[:50] for x in re.findall(r'(?<!\w)@([A-Za-z0-9_.-]+)', text or ''))

def _attach_content_metadata(post, body):
    for name in _extract_tags(body):
        tag=Hashtag.query.filter_by(name=name).first()
        if not tag:
            tag=Hashtag(name=name); db.session.add(tag); db.session.flush()
        db.session.add(PostHashtag(post_id=post.id, hashtag_id=tag.id))
    for username in _extract_mentions(body):
        user=User.query.filter(db.func.lower(User.username)==username).first()
        if user and user.id != current_user.id:
            db.session.add(PostMention(post_id=post.id, mentioned_user_id=user.id))
            notify(user.id,'mention',f'@{current_user.username} mentioned you in a post.')

@bp.get('/')
@login_required
def home():
    posts=[p for p in visible_posts() if p.visibility=='public' or p.user_id==current_user.id or Follow.query.filter_by(follower_id=current_user.id,following_id=p.user_id).first()]
    stories=Story.query.filter(Story.expires_at>now()).order_by(desc(Story.created_at)).limit(30).all()
    log_event('feed_view',count=len(posts)); db.session.commit()
    return render_template('home.html',posts=posts,stories=stories,listings=Listing.query.filter_by(status='active').limit(8).all(),events=Event.query.order_by(Event.starts_at).limit(8).all())

@bp.post('/post')
@login_required
def post():
    body=request.form.get('body','').strip(); url=request.form.get('media_url','').strip(); typ=request.form.get('media_type','text'); visibility=request.form.get('visibility','public')
    if typ not in ('text','image','video','audio','reel','podcast') or visibility not in ('public','followers','only_me') or (not body and not url):
        flash('Add text or media with valid settings.','error'); return redirect(url_for('web.home'))
    p=Post(user_id=current_user.id,body=body[:5000],media_url=url[:1000],media_type=typ,visibility=visibility)
    db.session.add(p); db.session.flush(); _attach_content_metadata(p,body)
    log_event('post_created',media_type=typ,visibility=visibility,hashtags=len(_extract_tags(body)))
    db.session.commit(); flash('Post published.','success'); return redirect(url_for('web.home'))

@bp.post('/post/<int:post_id>/like')
@login_required
def like_post(post_id):
    p=db.session.get(Post,post_id) or abort(404); r=Reaction.query.filter_by(user_id=current_user.id,post_id=p.id).first()
    if r: db.session.delete(r)
    else: db.session.add(Reaction(user_id=current_user.id,post_id=p.id,reaction_type='like')); notify(p.user_id,'like',f'@{current_user.username} liked your story.')
    db.session.commit(); return redirect(request.referrer or url_for('web.home'))

@bp.post('/post/<int:post_id>/comment')
@login_required
def comment_post(post_id):
    p=db.session.get(Post,post_id) or abort(404); body=request.form.get('body','').strip()
    if body: db.session.add(Comment(user_id=current_user.id,post_id=p.id,body=body[:1000])); notify(p.user_id,'comment',f'@{current_user.username} commented on your story.'); log_event('comment_created',post_id=p.id)
    db.session.commit(); return redirect(request.referrer or url_for('web.home'))

@bp.post('/follow/<int:user_id>')
@login_required
def follow_user(user_id):
    target=db.session.get(User,user_id) or abort(404)
    if target.id==current_user.id: flash('You cannot follow yourself.','error')
    else:
        f=Follow.query.filter_by(follower_id=current_user.id,following_id=target.id).first()
        if f: db.session.delete(f)
        else: db.session.add(Follow(follower_id=current_user.id,following_id=target.id)); notify(target.id,'follow',f'@{current_user.username} started following you.')
        db.session.commit()
    return redirect(request.referrer or url_for('web.home'))

@bp.get('/profile/<username>')
@login_required
def profile(username):
    user=User.query.filter_by(username=username).first_or_404(); following=Follow.query.filter_by(follower_id=current_user.id,following_id=user.id).first() is not None
    posts=Post.query.filter_by(user_id=user.id,visibility='public').order_by(desc(Post.created_at)).limit(30).all()
    stories=Story.query.filter(Story.user_id==user.id,Story.expires_at>now()).order_by(desc(Story.created_at)).all()
    return render_template('profile.html',user=user,posts=posts,is_following=following,stories=stories)

@bp.get('/search')
@login_required
def search():
    q=request.args.get('q','').strip()[:160]
    query_row=None
    results=[]
    users=[]; posts=[]; communities=[]; hubs=[]; listings=[]; events=[]; hashtags=[]; podcasts=[]; radios=[]; lives=[]
    if q:
        term=f'%{q}%'
        users=User.query.filter(User.is_active_account.is_(True),or_(User.username.ilike(term),User.display_name.ilike(term),User.bio.ilike(term))).order_by(User.username.asc()).limit(15).all()
        posts=Post.query.filter(Post.visibility=='public',or_(Post.body.ilike(term),Post.media_type.ilike(term))).order_by(desc(Post.created_at)).limit(25).all()
        communities=Community.query.filter(or_(Community.name.ilike(term),Community.description.ilike(term))).order_by(desc(Community.created_at)).limit(15).all()
        hubs=OrganisationalHub.query.filter(or_(OrganisationalHub.name.ilike(term),OrganisationalHub.description.ilike(term))).order_by(desc(OrganisationalHub.created_at)).limit(15).all()
        listings=Listing.query.filter(Listing.status=='active',or_(Listing.title.ilike(term),Listing.description.ilike(term))).order_by(desc(Listing.created_at)).limit(15).all()
        events=Event.query.filter(Event.status=='published',or_(Event.title.ilike(term),Event.description.ilike(term),Event.location.ilike(term),Event.category.ilike(term))).order_by(Event.starts_at.asc()).limit(15).all()
        hashtags=Hashtag.query.filter(Hashtag.name.ilike(term.lstrip('%').lstrip('#')+'%')).order_by(desc(Hashtag.created_at)).limit(15).all()
        podcasts=PodcastSeries.query.filter(or_(PodcastSeries.title.ilike(term),PodcastSeries.description.ilike(term),PodcastSeries.category.ilike(term))).order_by(desc(PodcastSeries.created_at)).limit(15).all()
        radios=RadioStation.query.filter(or_(RadioStation.name.ilike(term),RadioStation.description.ilike(term),RadioStation.category.ilike(term))).order_by(desc(RadioStation.created_at)).limit(15).all()
        lives=LiveBroadcastSession.query.filter(LiveBroadcastSession.status=='live',or_(LiveBroadcastSession.title.ilike(term),LiveBroadcastSession.description.ilike(term))).order_by(desc(LiveBroadcastSession.viewer_count)).limit(15).all()
        total=sum(map(len,[users,posts,communities,hubs,listings,events,hashtags,podcasts,radios,lives]))
        query_row=SearchQuery(user_id=current_user.id,query=q,result_count=total); db.session.add(query_row); db.session.flush()
        log_event('advanced_search',query=q,result_count=total)
        db.session.commit()
    return render_template('search.html',q=q,users=users,posts=posts,communities=communities,hubs=hubs,listings=listings,events=events,hashtags=hashtags,podcasts=podcasts,radios=radios,lives=lives,query_id=query_row.id if query_row else 0)

@bp.get('/search/suggestions')
@login_required
def search_suggestions():
    q=request.args.get('q','').strip()[:80]
    if not q: return jsonify(suggestions=[])
    term=f'{q.lstrip("#")}%' ; out=[]
    for u in User.query.filter(User.is_active_account.is_(True),User.username.ilike(term)).order_by(User.username).limit(5): out.append({'type':'person','label':'@'+u.username,'url':url_for('web.profile',username=u.username)})
    for h in Hashtag.query.filter(Hashtag.name.ilike(term)).order_by(Hashtag.name).limit(5): out.append({'type':'hashtag','label':'#'+h.name,'url':url_for('web.hashtag',name=h.name)})
    for s in PodcastSeries.query.filter(PodcastSeries.title.ilike(f'%{q}%')).order_by(desc(PodcastSeries.created_at)).limit(3): out.append({'type':'podcast','label':s.title,'url':url_for('media_broadcast.podcast_detail',series_id=s.id)})
    for r in RadioStation.query.filter(RadioStation.name.ilike(f'%{q}%')).order_by(desc(RadioStation.created_at)).limit(3): out.append({'type':'radio','label':r.name,'url':url_for('media_broadcast.station_detail',slug=r.slug)})
    return jsonify(suggestions=out[:15])

@bp.post('/search/click')
@login_required
def search_click():
    data=request.get_json(silent=True) or request.form
    query_id=int(data.get('query_id',0) or 0); target_type=str(data.get('type',''))[:40]; target_id=int(data.get('id',0) or 0); position=int(data.get('position',0) or 0)
    row=db.session.get(SearchQuery,query_id)
    if not row or row.user_id!=current_user.id or target_id<=0: return jsonify(ok=False),400
    db.session.add(SearchClick(user_id=current_user.id,query_id=row.id,target_type=target_type,target_id=target_id,position=position)); db.session.commit(); return jsonify(ok=True)

@bp.get('/notifications')
@login_required
def notifications():
    rows=Notification.query.filter_by(user_id=current_user.id).order_by(desc(Notification.created_at)).limit(100).all()
    unread=Notification.query.filter_by(user_id=current_user.id,is_read=False).count()
    return render_template('notifications.html',notifications=rows,unread=unread)

@bp.post('/notifications/read-all')
@login_required
def notifications_read_all():
    Notification.query.filter_by(user_id=current_user.id,is_read=False).update({'is_read':True})
    db.session.commit()
    return redirect(url_for('web.notifications'))

@bp.post('/notifications/<int:notification_id>/read')
@login_required
def notification_read(notification_id):
    item=db.session.get(Notification,notification_id) or abort(404)
    if item.user_id != current_user.id: abort(403)
    item.is_read=True; db.session.commit()
    return redirect(request.referrer or url_for('web.notifications'))


@bp.post('/post/<int:post_id>/bookmark')
@login_required
def bookmark_post(post_id):
    p=db.session.get(Post,post_id) or abort(404)
    row=PostBookmark.query.filter_by(post_id=p.id,user_id=current_user.id).first()
    if row: db.session.delete(row); flash('Removed from bookmarks.','success')
    else: db.session.add(PostBookmark(post_id=p.id,user_id=current_user.id)); flash('Saved to bookmarks.','success')
    log_event('post_bookmark',post_id=p.id)
    db.session.commit(); return redirect(request.referrer or url_for('web.home'))

@bp.post('/post/<int:post_id>/repost')
@login_required
def repost_post(post_id):
    p=db.session.get(Post,post_id) or abort(404)
    existing=PostShare.query.filter_by(post_id=p.id,user_id=current_user.id,share_type='repost').first()
    if existing:
        flash('You already reposted this content.','error')
    else:
        db.session.add(PostShare(post_id=p.id,user_id=current_user.id,share_type='repost'))
        if p.user_id != current_user.id: notify(p.user_id,'repost',f'@{current_user.username} reposted your content.')
        log_event('post_repost',post_id=p.id); flash('Post reposted.','success')
    db.session.commit(); return redirect(request.referrer or url_for('web.home'))

@bp.post('/post/<int:post_id>/report')
@login_required
def report_content(post_id):
    p=db.session.get(Post,post_id) or abort(404)
    from .models import Report
    reason=request.form.get('reason','Other').strip()[:120] or 'Other'
    db.session.add(Report(reporter_id=current_user.id,target_type='post',target_id=p.id,reason=reason))
    log_event('content_reported',post_id=p.id,reason=reason); db.session.commit(); flash('Report submitted for moderation.','success')
    return redirect(request.referrer or url_for('web.home'))

@bp.get('/bookmarks')
@login_required
def bookmarks():
    rows=PostBookmark.query.filter_by(user_id=current_user.id).order_by(desc(PostBookmark.created_at)).limit(100).all()
    return render_template('bookmarks.html',rows=rows)

@bp.get('/hashtag/<name>')
@login_required
def hashtag(name):
    clean=name.lstrip('#').lower()[:100]
    tag=Hashtag.query.filter_by(name=clean).first()
    posts=[] if not tag else [x.post for x in PostHashtag.query.filter_by(hashtag_id=tag.id).order_by(desc(PostHashtag.created_at)).limit(50).all() if x.post.visibility=='public' or x.post.user_id==current_user.id]
    log_event('hashtag_view',hashtag=clean,results=len(posts)); db.session.commit()
    return render_template('hashtag.html',name=clean,posts=posts)

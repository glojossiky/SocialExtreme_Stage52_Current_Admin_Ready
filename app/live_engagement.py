"""Stage 42 — interactive live-community controls."""
import json, uuid
from datetime import timedelta
from flask import Blueprint, request, jsonify, abort, render_template
from flask_login import login_required, current_user
from . import db
from .models import (LiveBroadcastSession, LiveChatMessage, LiveReaction, LiveChatMute,
    LivePoll, LivePollOption, LivePollVote, LiveQuestion, LiveSubscription, BroadcastGift, now)

bp=Blueprint('live_engagement', __name__, url_prefix='/live-engagement')

def get_broadcast(bid): return db.session.get(LiveBroadcastSession,bid) or abort(404)
def manager(b): return b.owner_id==current_user.id or current_user.role in ('admin','moderator')
def active_sub(b,uid): return LiveSubscription.query.filter_by(broadcast_id=b.id,user_id=uid,status='active').first() is not None

def serialize_poll(p):
    return {'id':p.id,'question':p.question,'status':p.status,'ends_at':p.ends_at.isoformat() if p.ends_at else None,
            'options':[{'id':o.id,'text':o.text,'votes':LivePollVote.query.filter_by(option_id=o.id).count()} for o in p.options]}

@bp.get('/<int:broadcast_id>')
def viewer(broadcast_id):
    b=get_broadcast(broadcast_id)
    if b.visibility!='public' and (not current_user.is_authenticated or b.owner_id!=current_user.id): abort(403)
    polls=LivePoll.query.filter_by(broadcast_id=b.id,status='active').all()
    questions=LiveQuestion.query.filter_by(broadcast_id=b.id,status='open').order_by(LiveQuestion.created_at.desc()).limit(50).all()
    return render_template('live_engagement.html',broadcast=b,polls=polls,questions=questions,subscribed=current_user.is_authenticated and active_sub(b,current_user.id))

@bp.post('/<int:broadcast_id>/subscribe')
@login_required
def subscribe(broadcast_id):
    b=get_broadcast(broadcast_id)
    if b.owner_id==current_user.id: return jsonify(ok=False,message='You cannot subscribe to yourself.'),400
    row=LiveSubscription.query.filter_by(broadcast_id=b.id,user_id=current_user.id).first()
    if row: row.status='cancelled' if row.status=='active' else 'active'
    else: row=LiveSubscription(broadcast_id=b.id,user_id=current_user.id); db.session.add(row)
    db.session.commit(); return jsonify(ok=True,subscribed=row.status=='active')

@bp.post('/<int:broadcast_id>/polls')
@login_required
def create_poll(broadcast_id):
    b=get_broadcast(broadcast_id)
    if not manager(b): abort(403)
    data=request.get_json(silent=True) or request.form
    q=str(data.get('question','')).strip()[:500]; raw=data.get('options',[])
    if isinstance(raw,str): raw=[x.strip() for x in raw.split('|') if x.strip()]
    raw=list(dict.fromkeys([str(x).strip()[:200] for x in raw if str(x).strip()]))[:8]
    if not q or len(raw)<2: return jsonify(ok=False,message='A poll needs a question and at least two options.'),400
    LivePoll.query.filter_by(broadcast_id=b.id,status='active').update({'status':'closed'})
    p=LivePoll(broadcast_id=b.id,question=q,status='active',ends_at=now()+timedelta(minutes=max(1,min(int(data.get('minutes',15)),120))))
    db.session.add(p); db.session.flush()
    for text in raw: db.session.add(LivePollOption(poll_id=p.id,text=text))
    db.session.commit(); return jsonify(ok=True,poll=serialize_poll(p))

@bp.post('/poll/<int:poll_id>/vote')
@login_required
def vote_poll(poll_id):
    p=db.session.get(LivePoll,poll_id) or abort(404)
    if p.status!='active': return jsonify(ok=False,message='Poll is closed.'),400
    if p.ends_at and p.ends_at<now(): p.status='closed'; db.session.commit(); return jsonify(ok=False,message='Poll has ended.'),400
    data = request.get_json(silent=True) or request.form
    try:
        option_id = int(data.get('option_id', 0) or 0)
    except (TypeError, ValueError):
        return jsonify(ok=False, message='Invalid option.'), 400
    opt = db.session.get(LivePollOption, option_id)
    if not opt or opt.poll_id != p.id: return jsonify(ok=False,message='Invalid option.'),400
    old=LivePollVote.query.filter_by(poll_id=p.id,user_id=current_user.id).first()
    if old: old.option_id=opt.id
    else: db.session.add(LivePollVote(poll_id=p.id,option_id=opt.id,user_id=current_user.id))
    db.session.commit(); return jsonify(ok=True,poll=serialize_poll(p))

@bp.post('/poll/<int:poll_id>/close')
@login_required
def close_poll(poll_id):
    p=db.session.get(LivePoll,poll_id) or abort(404); b=get_broadcast(p.broadcast_id)
    if not manager(b): abort(403)
    p.status='closed'; db.session.commit(); return jsonify(ok=True)

@bp.post('/<int:broadcast_id>/questions')
@login_required
def ask_question(broadcast_id):
    b=get_broadcast(broadcast_id)
    if b.status!='live': return jsonify(ok=False,message='Broadcast is not live.'),400
    body=str((request.get_json(silent=True) or request.form).get('question','')).strip()[:1000]
    if not body: return jsonify(ok=False,message='Question required.'),400
    q=LiveQuestion(broadcast_id=b.id,user_id=current_user.id,question=body); db.session.add(q); db.session.commit()
    return jsonify(ok=True,question={'id':q.id,'user_id':q.user_id,'username':current_user.username,'question':q.question,'status':q.status})

@bp.post('/question/<int:question_id>/action')
@login_required
def question_action(question_id):
    q=db.session.get(LiveQuestion,question_id) or abort(404); b=get_broadcast(q.broadcast_id)
    if not manager(b): abort(403)
    action=str((request.get_json(silent=True) or request.form).get('action','')).lower()
    if action not in ('answer','dismiss','pin'): return jsonify(ok=False,message='Invalid action.'),400
    q.status={'answer':'answered','dismiss':'dismissed','pin':'pinned'}[action]; q.pinned=action=='pin'; db.session.commit(); return jsonify(ok=True,status=q.status,pinned=q.pinned)

@bp.post('/<int:broadcast_id>/chat/<int:message_id>/delete')
@login_required
def delete_chat(broadcast_id,message_id):
    b=get_broadcast(broadcast_id)
    if not manager(b): abort(403)
    m=db.session.get(LiveChatMessage,message_id) or abort(404)
    if m.broadcast_id!=b.id: abort(404)
    m.is_deleted=True; db.session.commit(); return jsonify(ok=True)

@bp.get('/<int:broadcast_id>/analytics')
@login_required
def analytics(broadcast_id):
    b=get_broadcast(broadcast_id)
    if not manager(b): abort(403)
    messages=LiveChatMessage.query.filter_by(broadcast_id=b.id).count()
    reactions=LiveReaction.query.filter_by(broadcast_id=b.id).count()
    subscriptions=LiveSubscription.query.filter_by(broadcast_id=b.id,status='active').count()
    questions=LiveQuestion.query.filter_by(broadcast_id=b.id).count()
    gifts=BroadcastGift.query.filter_by(broadcast_id=b.id,status='completed').all()
    gift_units=sum(x.amount_units for x in gifts)
    return jsonify(ok=True,analytics={'viewers':b.viewer_count,'peak_viewers':b.peak_viewers,'chat_messages':messages,'reactions':reactions,'active_subscribers':subscriptions,'questions':questions,'gift_units':gift_units})

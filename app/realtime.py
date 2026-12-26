from flask_login import current_user
from flask import request
from flask_socketio import SocketIO, emit, join_room, leave_room
from sqlalchemy import or_
from . import db
from .models import Conversation, ConversationMember, Message, MessageBlock, Notification, AnalyticsEvent, now
from .mobile_realtime import authenticate_mobile_socket

socketio = SocketIO(async_mode="threading", cors_allowed_origins="*")
_online = {}



def socket_user():
    native = getattr(request, "socket_user", None)
    if native is not None:
        return native
    return current_user if current_user.is_authenticated else None

def room_name(conversation_id): return f"conversation:{conversation_id}"
def is_member(conversation_id, user_id): return ConversationMember.query.filter_by(conversation_id=conversation_id, user_id=user_id).first() is not None
def blocked(a,b):
    return MessageBlock.query.filter(or_(db.and_(MessageBlock.blocker_id==a,MessageBlock.blocked_id==b),db.and_(MessageBlock.blocker_id==b,MessageBlock.blocked_id==a))).first() is not None

def serialize_message(msg):
    return {"id":msg.id,"conversation_id":msg.conversation_id,"sender_id":msg.sender_id,"sender":msg.sender.username,"body":msg.body,"created_at":msg.created_at.isoformat(),"read":bool(msg.is_read),"read_at":msg.read_at.isoformat() if msg.read_at else None}

@socketio.on("connect")
def connected(auth=None):
    # Browser clients authenticate through Flask-Login; native clients use a
    # short-lived Stage 30 bearer token supplied in Socket.IO auth payload.
    mobile_user = authenticate_mobile_socket(auth)
    if mobile_user:
        request.socket_user = mobile_user
    if not current_user.is_authenticated and not mobile_user:
        return False
    uid = mobile_user.id if mobile_user else socket_user().id
    _online[uid]=_online.get(uid,0)+1
    emit("presence",{"user_id":socket_user().id,"online":True},broadcast=True,include_self=False)

@socketio.on("disconnect")
def disconnected():
    if not socket_user(): return
    count=max(_online.get(socket_user().id,1)-1,0)
    if count: _online[socket_user().id]=count
    else:
        _online.pop(socket_user().id,None)
        emit("presence",{"user_id":socket_user().id,"online":False},broadcast=True,include_self=False)

@socketio.on("join_conversation")
def join_conversation(data):
    if not socket_user(): return emit("error_message",{"message":"Authentication required."})
    try: cid=int(data.get("conversation_id"))
    except (TypeError,ValueError): return emit("error_message",{"message":"Invalid conversation."})
    if not is_member(cid,socket_user().id): return emit("error_message",{"message":"You are not a member of this conversation."})
    join_room(room_name(cid)); emit("joined_conversation",{"conversation_id":cid})

@socketio.on("leave_conversation")
def leave_conversation(data):
    try: cid=int(data.get("conversation_id"))
    except (TypeError,ValueError): return
    if is_member(cid,socket_user().id): leave_room(room_name(cid))

@socketio.on("send_message")
def send_message(data):
    if not socket_user(): return emit("error_message",{"message":"Authentication required."})
    try: cid=int(data.get("conversation_id"))
    except (TypeError,ValueError): return emit("error_message",{"message":"Invalid conversation."})
    body=(data.get("body") or "").strip(); c=db.session.get(Conversation,cid)
    if not c or not is_member(cid,socket_user().id): return emit("error_message",{"message":"Conversation not found."})
    if not body or len(body)>5000: return emit("error_message",{"message":"Message must contain 1–5,000 characters."})
    other=next((m.user for m in c.members if m.user_id!=socket_user().id),None)
    if not other: return emit("error_message",{"message":"This real-time channel supports direct conversations."})
    if blocked(socket_user().id,other.id): return emit("error_message",{"message":"Messaging is blocked between these accounts."})
    msg=Message(conversation_id=cid,sender_id=socket_user().id,recipient_id=other.id,body=body); c.updated_at=now(); db.session.add(msg)
    db.session.add(Notification(user_id=other.id,kind="message",message=f"@{socket_user().username} sent you a message."))
    db.session.add(AnalyticsEvent(user_id=socket_user().id,name="message_sent_realtime",metadata_json="{}")); db.session.commit()
    payload=serialize_message(msg); emit("new_message",payload,to=room_name(cid)); emit("conversation_updated",{"conversation_id":cid,"message":payload},broadcast=True)

@socketio.on("typing")
def typing(data):
    if not socket_user(): return
    try: cid=int(data.get("conversation_id"))
    except (TypeError,ValueError): return
    if is_member(cid,socket_user().id): emit("typing",{"conversation_id":cid,"user_id":socket_user().id,"username":socket_user().username,"typing":bool(data.get("typing"))},to=room_name(cid),include_self=False)

@socketio.on("mark_read")
def mark_read(data):
    if not socket_user(): return
    try: cid=int(data.get("conversation_id"))
    except (TypeError,ValueError): return
    if not is_member(cid,socket_user().id): return
    unread=Message.query.filter_by(conversation_id=cid,recipient_id=socket_user().id,is_read=False,is_deleted=False).all(); read_at=now()
    for msg in unread: msg.is_read=True; msg.read_at=read_at
    member=ConversationMember.query.filter_by(conversation_id=cid,user_id=socket_user().id).first()
    if member: member.last_read_at=read_at
    db.session.commit(); emit("messages_read",{"conversation_id":cid,"reader_id":socket_user().id,"message_ids":[m.id for m in unread],"read_at":read_at.isoformat()},to=room_name(cid))

# Stage 19 — live broadcast room events.
def live_room_name(broadcast_id): return f"live-broadcast:{broadcast_id}"

def live_can_join(broadcast_id, user_id):
    from .models import LiveBroadcastSession
    b=db.session.get(LiveBroadcastSession,broadcast_id)
    return bool(b and b.status=='live' and (b.visibility=='public' or b.owner_id==user_id or socket_user().role in ('admin','moderator')))

@socketio.on('join_live_broadcast')
def join_live_broadcast(data):
    if not socket_user(): return emit('live_error',{'message':'Authentication required.'})
    try: bid=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return emit('live_error',{'message':'Invalid broadcast.'})
    if not live_can_join(bid,socket_user().id): return emit('live_error',{'message':'Broadcast is unavailable.'})
    join_room(live_room_name(bid)); emit('live_joined',{'broadcast_id':bid,'user_id':socket_user().id})
    emit('live_presence',{'user_id':socket_user().id,'online':True},to=live_room_name(bid),include_self=False)

@socketio.on('leave_live_broadcast')
def leave_live_broadcast(data):
    try: bid=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return
    leave_room(live_room_name(bid)); emit('live_presence',{'user_id':socket_user().id,'online':False},to=live_room_name(bid),include_self=False)

@socketio.on('live_chat')
def live_chat(data):
    from .models import LiveBroadcastSession, LiveChatMessage
    if not socket_user(): return emit('live_error',{'message':'Authentication required.'})
    try: bid=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return emit('live_error',{'message':'Invalid broadcast.'})
    b=db.session.get(LiveBroadcastSession,bid)
    if not b or b.status!='live': return emit('live_error',{'message':'Broadcast is not live.'})
    body=(data.get('body') or '').strip()[:1000]
    if not body: return
    msg=LiveChatMessage(broadcast_id=bid,user_id=socket_user().id,body=body); db.session.add(msg); db.session.commit()
    emit('live_chat_message',{'id':msg.id,'broadcast_id':bid,'user_id':socket_user().id,'username':socket_user().username,'body':body,'created_at':msg.created_at.isoformat()},to=live_room_name(bid))

@socketio.on('live_poll_update')
def live_poll_update(data):
    from .models import LivePoll, LivePollOption, LivePollVote, LiveBroadcastSession
    if not socket_user(): return
    try: bid=int(data.get('broadcast_id')); pid=int(data.get('poll_id')); oid=int(data.get('option_id'))
    except (TypeError,ValueError): return
    p=db.session.get(LivePoll,pid); b=db.session.get(LiveBroadcastSession,bid); opt=db.session.get(LivePollOption,oid)
    if not p or not b or not opt or p.broadcast_id!=bid or opt.poll_id!=pid or p.status!='active': return
    old=LivePollVote.query.filter_by(poll_id=pid,user_id=socket_user().id).first()
    if old: old.option_id=oid
    else: db.session.add(LivePollVote(poll_id=pid,option_id=oid,user_id=socket_user().id))
    db.session.commit()
    counts=[{'option_id':x.id,'votes':LivePollVote.query.filter_by(option_id=x.id).count()} for x in p.options]
    emit('live_poll_update',{'broadcast_id':bid,'poll_id':pid,'counts':counts},to=live_room_name(bid))

@socketio.on('live_question')
def live_question(data):
    from .models import LiveBroadcastSession, LiveQuestion
    if not socket_user(): return
    try: bid=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return
    b=db.session.get(LiveBroadcastSession,bid); body=(data.get('question') or '').strip()[:1000]
    if not b or b.status!='live' or not body: return
    q=LiveQuestion(broadcast_id=bid,user_id=socket_user().id,question=body); db.session.add(q); db.session.commit()
    emit('live_question',{'id':q.id,'broadcast_id':bid,'user_id':q.user_id,'username':socket_user().username,'question':body,'status':q.status},to=live_room_name(bid))

@socketio.on('live_reaction')
def live_reaction(data):
    from .models import LiveBroadcastSession, LiveReaction
    if not socket_user(): return
    try: bid=int(data.get('broadcast_id'))
    except (TypeError,ValueError): return
    b=db.session.get(LiveBroadcastSession,bid)
    if not b or b.status!='live': return
    reaction=(data.get('reaction_type') or 'like')[:30]
    db.session.add(LiveReaction(broadcast_id=bid,user_id=socket_user().id,reaction_type=reaction)); db.session.commit()
    emit('live_reaction',{'broadcast_id':bid,'user_id':socket_user().id,'reaction_type':reaction},to=live_room_name(bid))

# Stage 21 — real-time notification center for every persisted Notification.
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy.orm import Session

@sqlalchemy_event.listens_for(Session, 'after_flush')
def _collect_new_notifications(session, flush_context):
    items=session.info.setdefault('_social_extreme_notifications', [])
    for obj in session.new:
        if isinstance(obj, Notification) and obj.user_id:
            items.append({'user_id':obj.user_id,'kind':obj.kind,'message':obj.message,'id':obj.id})

@sqlalchemy_event.listens_for(Session, 'after_commit')
def _emit_new_notifications(session):
    items=session.info.pop('_social_extreme_notifications', [])
    for item in items:
        socketio.emit('notification',item,to=f'user:{item["user_id"]}')

# Join a private room so notification events never broadcast across accounts.
@socketio.on('join_user_room')
def join_user_room(data=None):
    if socket_user():
        join_room(f'user:{socket_user().id}')

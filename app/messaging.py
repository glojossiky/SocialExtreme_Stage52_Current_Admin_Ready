from datetime import timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from sqlalchemy import or_, desc
from . import db
from .models import User, Conversation, ConversationMember, Message, MessageBlock, MessageReport, Notification, now, AnalyticsEvent

bp=Blueprint("messaging", __name__)

def blocked(a,b):
    return MessageBlock.query.filter(or_(
        db.and_(MessageBlock.blocker_id==a, MessageBlock.blocked_id==b),
        db.and_(MessageBlock.blocker_id==b, MessageBlock.blocked_id==a)
    )).first() is not None

def get_direct(a,b):
    rows=(Conversation.query.join(ConversationMember)
          .filter(Conversation.kind=="direct", ConversationMember.user_id==a).all())
    for c in rows:
        ids={m.user_id for m in c.members}
        if ids=={a,b}: return c
    return None

def ensure_direct(a,b):
    c=get_direct(a,b)
    if c: return c
    c=Conversation(kind="direct",created_at=now(),updated_at=now())
    db.session.add(c); db.session.flush()
    db.session.add_all([ConversationMember(conversation_id=c.id,user_id=a),ConversationMember(conversation_id=c.id,user_id=b)])
    return c

def unread_count(c,user_id):
    return Message.query.filter_by(conversation_id=c.id,recipient_id=user_id,is_read=False,is_deleted=False).count()

@bp.get("/messages")
@login_required
def inbox():
    memberships=ConversationMember.query.filter_by(user_id=current_user.id).all()
    conversations=[]
    for m in memberships:
        c=m.conversation
        other=next((x.user for x in c.members if x.user_id!=current_user.id),None)
        if other:
            conversations.append((c,other,unread_count(c,current_user.id)))
    conversations.sort(key=lambda x:x[0].updated_at or x[0].created_at,reverse=True)
    return render_template("messages.html",conversations=conversations)

@bp.get("/messages/<username>")
@login_required
def conversation(username):
    other=User.query.filter_by(username=username,is_active_account=True).first_or_404()
    if other.id==current_user.id:
        return redirect(url_for("messaging.inbox"))
    c=ensure_direct(current_user.id,other.id); db.session.commit()
    if blocked(current_user.id,other.id):
        flash("Messaging is blocked between these accounts.","error")
    rows=(Message.query.filter_by(conversation_id=c.id,is_deleted=False)
          .order_by(Message.created_at.asc()).limit(200).all())
    unread=Message.query.filter_by(conversation_id=c.id,recipient_id=current_user.id,is_read=False).all()
    for msg in unread:
        msg.is_read=True; msg.read_at=now()
    member=ConversationMember.query.filter_by(conversation_id=c.id,user_id=current_user.id).first()
    if member: member.last_read_at=now()
    db.session.commit()
    return render_template("conversation.html",other=other,conversation=c,messages=rows,is_blocked=blocked(current_user.id,other.id))

@bp.post("/messages/<username>/send")
@login_required
def send(username):
    other=User.query.filter_by(username=username,is_active_account=True).first_or_404()
    body=request.form.get("body","").strip()
    if other.id==current_user.id: abort(400)
    if blocked(current_user.id,other.id):
        flash("You cannot message this account while messaging is blocked.","error"); return redirect(url_for("messaging.conversation",username=other.username))
    if not body or len(body)>5000:
        flash("Enter a message up to 5,000 characters.","error"); return redirect(url_for("messaging.conversation",username=other.username))
    c=ensure_direct(current_user.id,other.id)
    db.session.add(Message(conversation_id=c.id,sender_id=current_user.id,recipient_id=other.id,body=body))
    c.updated_at=now()
    db.session.add(Notification(user_id=other.id,kind="message",message=f"@{current_user.username} sent you a message."))
    db.session.add(AnalyticsEvent(user_id=current_user.id,name="message_sent",metadata_json="{}"))
    db.session.commit()
    return redirect(url_for("messaging.conversation",username=other.username))

@bp.post("/messages/<username>/block")
@login_required
def block(username):
    other=User.query.filter_by(username=username,is_active_account=True).first_or_404()
    if other.id!=current_user.id and not MessageBlock.query.filter_by(blocker_id=current_user.id,blocked_id=other.id).first():
        db.session.add(MessageBlock(blocker_id=current_user.id,blocked_id=other.id)); db.session.commit(); flash("Messaging blocked.","success")
    return redirect(url_for("messaging.conversation",username=other.username))

@bp.post("/messages/<username>/unblock")
@login_required
def unblock(username):
    other=User.query.filter_by(username=username,is_active_account=True).first_or_404()
    row=MessageBlock.query.filter_by(blocker_id=current_user.id,blocked_id=other.id).first()
    if row: db.session.delete(row); db.session.commit()
    flash("Messaging unblocked.","success")
    return redirect(url_for("messaging.conversation",username=other.username))

@bp.post("/messages/report/<int:message_id>")
@login_required
def report_message(message_id):
    msg=db.session.get(Message,message_id) or abort(404)
    if msg.sender_id==current_user.id: abort(403)
    reason=request.form.get("reason","Unspecified").strip()[:200] or "Unspecified"
    db.session.add(MessageReport(reporter_id=current_user.id,message_id=msg.id,reason=reason))
    db.session.commit(); flash("Message reported to moderation.","success")
    return redirect(request.referrer or url_for("messaging.inbox"))

@bp.get("/api/messages")
@login_required
def api_conversations():
    memberships=ConversationMember.query.filter_by(user_id=current_user.id).all()
    out=[]
    for m in memberships:
        c=m.conversation; other=next((x.user for x in c.members if x.user_id!=current_user.id),None)
        if other: out.append({"id":c.id,"username":other.username,"display_name":other.display_name,"unread":unread_count(c,current_user.id),"updated_at":(c.updated_at or c.created_at).isoformat()})
    out.sort(key=lambda x:x["updated_at"],reverse=True)
    return jsonify(out)

@bp.get("/api/messages/<int:conversation_id>")
@login_required
def api_messages(conversation_id):
    c=db.session.get(Conversation,conversation_id) or abort(404)
    if not any(m.user_id==current_user.id for m in c.members): abort(403)
    rows=Message.query.filter_by(conversation_id=c.id,is_deleted=False).order_by(Message.created_at.asc()).limit(200).all()
    return jsonify([{"id":x.id,"sender_id":x.sender_id,"sender":x.sender.username,"body":x.body,"created_at":x.created_at.isoformat(),"read":x.is_read} for x in rows])

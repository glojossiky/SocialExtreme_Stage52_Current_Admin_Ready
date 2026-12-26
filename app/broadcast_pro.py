import hashlib, secrets, json
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from . import db
from .models import (LiveBroadcastSession, BroadcastProducer, BroadcastGuest, BroadcastStreamCredential,
                     BroadcastGift, BroadcastRecording, BroadcastProvider, Notification, SecurityEvent, AnalyticsEvent, User, now)

bp=Blueprint('broadcast_pro', __name__, url_prefix='/broadcast')


def audit(event, details=''):
    db.session.add(SecurityEvent(user_id=current_user.id if current_user.is_authenticated else None,
        event_type=event, severity='info', details=details[:2000], ip_address=request.remote_addr or ''))


def owner_or_staff(b):
    if b.owner_id == current_user.id or current_user.role in ('admin','moderator'):
        return True
    return BroadcastProducer.query.filter_by(broadcast_id=b.id,user_id=current_user.id,role='producer',status='active').first() is not None


def make_stream_key():
    return 'sxt_live_' + secrets.token_urlsafe(28)


def key_hash(key):
    return hashlib.sha256(key.encode()).hexdigest()


@bp.get('/<int:broadcast_id>/studio')
@login_required
def studio(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_staff(b): abort(403)
    producers=BroadcastProducer.query.filter_by(broadcast_id=b.id).all()
    guests=BroadcastGuest.query.filter_by(broadcast_id=b.id).order_by(BroadcastGuest.created_at.desc()).all()
    credentials=BroadcastStreamCredential.query.filter_by(broadcast_id=b.id,active=True).order_by(BroadcastStreamCredential.created_at.desc()).all()
    recordings=BroadcastRecording.query.filter_by(broadcast_id=b.id).order_by(BroadcastRecording.created_at.desc()).all()
    providers=BroadcastProvider.query.filter_by(broadcast_id=b.id,enabled=True).all()
    return render_template('broadcast_studio.html',broadcast=b,producers=producers,guests=guests,credentials=credentials,recordings=recordings,providers=providers)


@bp.post('/<int:broadcast_id>/stream-key')
@login_required
def regenerate_key(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_staff(b): abort(403)
    BroadcastStreamCredential.query.filter_by(broadcast_id=b.id,active=True).update({'active':False})
    key=make_stream_key(); cred=BroadcastStreamCredential(broadcast_id=b.id,key_hash=key_hash(key),key_prefix=key[:18],active=True)
    db.session.add(cred); db.session.flush(); audit('broadcast_stream_key_regenerated',f'broadcast={b.id} credential={cred.id}')
    db.session.commit()
    flash(f'New stream key created. Copy it now: {key}', 'success')
    return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))


@bp.post('/<int:broadcast_id>/cohost')
@login_required
def add_cohost(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if b.owner_id != current_user.id: abort(403)
    username=request.form.get('username','').strip().lower(); role=request.form.get('role','cohost')
    user=User.query.filter_by(username=username).first()
    if not user or user.id==b.owner_id or role not in ('cohost','producer'):
        flash('Choose a valid user and role.','error'); return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))
    existing=BroadcastProducer.query.filter_by(broadcast_id=b.id,user_id=user.id).first()
    if existing:
        existing.status='active'; existing.role=role
    else:
        db.session.add(BroadcastProducer(broadcast_id=b.id,user_id=user.id,role=role,status='active'))
    db.session.add(Notification(user_id=user.id,kind='broadcast_role',message=f'You were added as {role} to the broadcast “{b.title}”.'))
    audit('broadcast_staff_added',f'broadcast={b.id} user={user.id} role={role}'); db.session.commit()
    flash(f'@{user.username} added as {role}.','success')
    return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))


@bp.post('/<int:broadcast_id>/guest')
@login_required
def invite_guest(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_staff(b): abort(403)
    username=request.form.get('username','').strip().lower(); user=User.query.filter_by(username=username).first()
    if not user:
        flash('User not found.','error'); return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))
    guest=BroadcastGuest(broadcast_id=b.id,user_id=user.id,invited_by=current_user.id,status='invited')
    db.session.add(guest); db.session.add(Notification(user_id=user.id,kind='broadcast_guest_invite',message=f'You were invited to join “{b.title}” as a guest.'))
    audit('broadcast_guest_invited',f'broadcast={b.id} user={user.id}'); db.session.commit()
    flash(f'Guest invitation sent to @{user.username}.','success')
    return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))


@bp.post('/guest/<int:guest_id>/<action>')
@login_required
def guest_response(guest_id, action):
    guest=db.session.get(BroadcastGuest,guest_id) or abort(404)
    if guest.user_id != current_user.id: abort(403)
    if action not in ('accept','decline'): abort(400)
    guest.status='accepted' if action=='accept' else 'declined'; guest.responded_at=now(); db.session.commit()
    return redirect(url_for('broadcast_pro.studio',broadcast_id=guest.broadcast_id))


@bp.post('/<int:broadcast_id>/gift')
@login_required
def gift(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if b.status!='live': flash('Gifts are available only while the broadcast is live.','error'); return redirect(url_for('live.room',broadcast_id=b.id))
    try: amount=int(request.form.get('amount','0'))
    except ValueError: amount=0
    if amount<=0 or amount>1000000:
        flash('Enter a valid gift amount.','error'); return redirect(url_for('live.room',broadcast_id=b.id))
    if b.owner_id==current_user.id:
        flash('You cannot gift yourself.','error'); return redirect(url_for('live.room',broadcast_id=b.id))
    from .tokens import wallet_for, record
    sender=wallet_for(current_user.id); receiver=wallet_for(b.owner_id)
    if sender.available_units < amount:
        flash('Insufficient SXT balance for this gift.','error'); return redirect(url_for('live.room',broadcast_id=b.id))
    ref=secrets.token_urlsafe(18)
    obj=BroadcastGift(broadcast_id=b.id,sender_id=current_user.id,recipient_id=b.owner_id,amount_units=amount,reference=ref,status='completed')
    db.session.add(obj); db.session.flush()
    try:
        record(sender,'debit',amount,'live_gift_sent',f'gift:{obj.id}:sender',b.owner_id,{'gift_id':obj.id})
        record(receiver,'credit',amount,'live_gift_received',f'gift:{obj.id}:receiver',current_user.id,{'gift_id':obj.id})
        db.session.add(Notification(user_id=b.owner_id,kind='live_gift',message=f'You received {amount} SXT from @{current_user.username} during “{b.title}”.'))
        db.session.add(AnalyticsEvent(user_id=current_user.id,name='live_gift_sent',metadata_json=json.dumps({'broadcast_id':b.id,'amount':amount})))
        db.session.commit(); flash(f'{amount} SXT gift sent.','success')
    except Exception as exc:
        db.session.rollback(); flash(str(exc),'error')
    return redirect(url_for('live.room',broadcast_id=b.id))


@bp.post('/<int:broadcast_id>/recording')
@login_required
def recording(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_staff(b): abort(403)
    rec=BroadcastRecording(broadcast_id=b.id,status='processing',title=request.form.get('title','').strip()[:200],playback_url=request.form.get('playback_url','').strip()[:1000])
    db.session.add(rec); audit('broadcast_recording_created',f'broadcast={b.id} recording={rec.id}'); db.session.commit()
    flash('Recording archive created in processing state. Connect a storage/transcoding provider to complete it.','success')
    return redirect(url_for('broadcast_pro.studio',broadcast_id=b.id))


@bp.get('/api/<int:broadcast_id>/health')
@login_required
def health(broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id) or abort(404)
    if not owner_or_staff(b) and not (b.visibility=='public' and b.status=='live'): abort(403)
    return jsonify({'broadcast_id':b.id,'status':b.status,'broadcast_type':b.broadcast_type,'viewer_count':b.viewer_count,'peak_viewers':b.peak_viewers,'playback_ready':bool(b.playback_url),'provider_configured':BroadcastProvider.query.filter_by(broadcast_id=b.id,enabled=True).count()>0})

import json
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import desc
from . import db
from .models import User, Post, Report, MessageReport, Message, AuditLog, SecurityEvent, Notification, now

bp=Blueprint('admin', __name__, url_prefix='/admin')

ADMIN_ROLES={'admin','moderator'}

def staff_required():
    if not current_user.is_authenticated or current_user.role not in ADMIN_ROLES:
        abort(403)

def audit(action, target_type='', target_id=None, details=''):
    db.session.add(AuditLog(actor_id=current_user.id, action=action, target_type=target_type, target_id=target_id, details=details[:2000], ip_address=request.remote_addr or ''))

def security(event_type, severity='info', details='', user_id=None):
    db.session.add(SecurityEvent(user_id=user_id, event_type=event_type, severity=severity, details=details[:2000], ip_address=request.remote_addr or ''))

@bp.before_request
def guard():
    login_required(lambda: None)()
    staff_required()

@bp.get('/')
def dashboard():
    stats={
        'users':User.query.count(),
        'active_users':User.query.filter_by(is_active_account=True).count(),
        'posts':Post.query.count(),
        'open_reports':Report.query.filter_by(status='open').count(),
        'message_reports':MessageReport.query.filter_by(status='open').count(),
    }
    recent_reports=Report.query.order_by(desc(Report.created_at)).limit(20).all()
    recent_message_reports=MessageReport.query.order_by(desc(MessageReport.created_at)).limit(20).all()
    recent_audit=AuditLog.query.order_by(desc(AuditLog.created_at)).limit(20).all()
    return render_template('admin_dashboard.html',stats=stats,recent_reports=recent_reports,recent_message_reports=recent_message_reports,recent_audit=recent_audit)

@bp.get('/users')
def users():
    q=request.args.get('q','').strip()
    query=User.query
    if q: query=query.filter(User.username.ilike(f'%{q}%'))
    rows=query.order_by(desc(User.created_at)).limit(100).all()
    return render_template('admin_users.html',users=rows,q=q)

@bp.post('/users/<int:user_id>/status')
def user_status(user_id):
    user=db.session.get(User,user_id) or abort(404)
    if user.id==current_user.id: flash('You cannot disable your own account.','error'); return redirect(url_for('admin.users'))
    user.is_active_account=not user.is_active_account
    action='account_enabled' if user.is_active_account else 'account_disabled'
    audit(action,'user',user.id,f'Changed account active status to {user.is_active_account}.')
    security('admin_account_status_change','warning','Administrative account status change.',user.id)
    db.session.commit(); flash(f'Account @{user.username} updated.','success'); return redirect(url_for('admin.users'))

@bp.post('/users/<int:user_id>/role')
def user_role(user_id):
    user=db.session.get(User,user_id) or abort(404)
    role=request.form.get('role','user').strip()
    if role not in {'user','moderator','admin'}: abort(400)
    if user.id==current_user.id and role!='admin': flash('Keep your own administrator role while managing this dashboard.','error'); return redirect(url_for('admin.users'))
    user.role=role; audit('role_changed','user',user.id,f'Role changed to {role}.'); security('admin_role_change','warning',f'Role changed to {role}.',user.id); db.session.commit(); flash(f'Role for @{user.username} changed to {role}.','success'); return redirect(url_for('admin.users'))

@bp.post('/reports/<int:report_id>/resolve')
def resolve_report(report_id):
    report=db.session.get(Report,report_id) or abort(404)
    report.status='resolved'; audit('report_resolved','report',report.id); db.session.commit(); flash('Report resolved.','success'); return redirect(url_for('admin.dashboard'))

@bp.post('/message-reports/<int:report_id>/resolve')
def resolve_message_report(report_id):
    report=db.session.get(MessageReport,report_id) or abort(404)
    report.status='resolved'; audit('message_report_resolved','message_report',report.id); db.session.commit(); flash('Message report resolved.','success'); return redirect(url_for('admin.dashboard'))

@bp.post('/posts/<int:post_id>/remove')
def remove_post(post_id):
    post=db.session.get(Post,post_id) or abort(404)
    owner=post.user_id
    db.session.delete(post); audit('post_removed','post',post_id,'Removed by moderation.'); security('moderation_content_removed','warning','Post removed by staff.',owner); db.session.commit(); flash('Post removed.','success'); return redirect(url_for('admin.dashboard'))

@bp.get('/audit')
def audit_page():
    logs=AuditLog.query.order_by(desc(AuditLog.created_at)).limit(200).all()
    security_events=SecurityEvent.query.order_by(desc(SecurityEvent.created_at)).limit(200).all()
    return render_template('admin_audit.html',logs=logs,security_events=security_events)

@bp.get('/verification')
def verification_queue():
    from .models import VerificationRequest
    rows=VerificationRequest.query.order_by(desc(VerificationRequest.created_at)).limit(100).all()
    return render_template('admin_verification.html',requests=rows)

@bp.post('/verification/<int:request_id>/<action>')
def verification_action(request_id,action):
    from .models import VerificationRequest, UserVerification, ReputationEvent, now
    item=db.session.get(VerificationRequest,request_id) or abort(404)
    if action not in {'approve','reject'}: abort(400)
    item.status='approved' if action=='approve' else 'rejected'; item.reviewer_id=current_user.id; item.reviewed_at=now()
    if action=='approve':
        v=UserVerification.query.filter_by(user_id=item.user_id).first() or UserVerification(user_id=item.user_id)
        v.status='verified'; v.badge_type='identity'; v.verified_at=now(); db.session.add(v)
        db.session.add(ReputationEvent(user_id=item.user_id,event_type='verification',points=100,reference_type='verification',reference_id=item.id))
    db.session.commit(); flash('Verification request updated.','success'); return redirect(url_for('admin.verification_queue'))
flaAS
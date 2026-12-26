"""Stage 37 mobile production-delivery APIs."""
from flask import Blueprint, jsonify, request
from .mobile_api import mobile_auth
from .models import MobileDevice, Notification
from . import db

bp=Blueprint('mobile_stage37',__name__,url_prefix='/api/v1')

@bp.post('/push/register')
@mobile_auth
def register_push():
    data=request.get_json(silent=True) or {}; token=str(data.get('push_token','')).strip(); provider=str(data.get('provider','')).lower()
    if not token or provider not in {'fcm','apns'}: return jsonify(error='push_token_and_provider_required'),400
    device_id=data.get('device_id')
    q=MobileDevice.query.filter_by(user_id=request.mobile_user.id)
    device=q.filter_by(id=int(device_id)).first() if str(device_id).isdigit() else q.order_by(MobileDevice.id.desc()).first()
    if not device: return jsonify(error='device_not_found'),404
    device.push_token=token; device.push_provider=provider; db.session.commit()
    return jsonify(ok=True,device_id=device.id,provider=provider)

@bp.get('/notifications/center')
@mobile_auth
def notification_center():
    limit=min(max(int(request.args.get('limit',30)),1),100)
    rows=Notification.query.filter_by(user_id=request.mobile_user.id).order_by(Notification.created_at.desc()).limit(limit).all()
    return jsonify(items=[{'id':n.id,'kind':n.kind,'message':n.message,'read':n.is_read,'created_at':n.created_at.isoformat(),'deep_link':f'socialextreme://notifications/{n.id}'} for n in rows])

"""Stage 51: enterprise microservices control-plane and service gateway foundation."""
import hashlib, hmac, json, os, time, uuid
from dataclasses import dataclass
from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user

bp = Blueprint('microservices_stage51', __name__, url_prefix='/enterprise/services')

SERVICE_DEFINITIONS = {
    'identity': {'version':'v1','path':'/internal/identity','queue':'identity'},
    'social': {'version':'v1','path':'/internal/social','queue':'social'},
    'messaging': {'version':'v1','path':'/internal/messaging','queue':'messaging'},
    'media': {'version':'v1','path':'/internal/media','queue':'media'},
    'live': {'version':'v1','path':'/internal/live','queue':'live'},
    'creator': {'version':'v1','path':'/internal/creator','queue':'creator'},
    'payments': {'version':'v1','path':'/internal/payments','queue':'financial'},
    'advertising': {'version':'v1','path':'/internal/advertising','queue':'advertising'},
    'marketplace': {'version':'v1','path':'/internal/marketplace','queue':'marketplace'},
    'events': {'version':'v1','path':'/internal/events','queue':'events'},
    'search': {'version':'v1','path':'/internal/search','queue':'search'},
    'notifications': {'version':'v1','path':'/internal/notifications','queue':'notifications'},
    'analytics': {'version':'v1','path':'/internal/analytics','queue':'analytics'},
}

@dataclass(frozen=True)
class ServiceEndpoint:
    name: str
    base_url: str
    version: str
    timeout: float = 5.0

def service_url(name):
    item = SERVICE_DEFINITIONS[name]
    env = 'SERVICE_' + name.upper() + '_URL'
    return os.getenv(env, f"http://{name}:8000")

def signed_service_headers(service, body=b''):
    secret = os.getenv('SERVICE_MESH_SECRET', '')
    timestamp = str(int(time.time()))
    request_id = str(uuid.uuid4())
    payload = f'{service}.{timestamp}.{request_id}.'.encode() + body
    signature = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest() if secret else ''
    return {'X-Service-Name': service, 'X-Service-Timestamp': timestamp,
            'X-Service-Request-ID': request_id, 'X-Service-Signature': signature,
            'Content-Type': 'application/json'}

def verify_service_request(req):
    secret = os.getenv('SERVICE_MESH_SECRET', '')
    if not secret:
        return os.getenv('APP_ENV','development') != 'production'
    service = req.headers.get('X-Service-Name','')
    timestamp = req.headers.get('X-Service-Timestamp','')
    request_id = req.headers.get('X-Service-Request-ID','')
    signature = req.headers.get('X-Service-Signature','')
    if not service or not timestamp or not request_id or not signature:
        return False
    try:
        if abs(int(time.time()) - int(timestamp)) > int(os.getenv('SERVICE_MESH_SKEW_SECONDS','60')):
            return False
    except ValueError:
        return False
    body = req.get_data(cache=True) or b''
    payload = f'{service}.{timestamp}.{request_id}.'.encode() + body
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)

@bp.get('/registry')
def registry():
    # Internal service addresses are operational details, not public discovery data.
    if not current_user.is_authenticated:
        return jsonify({'error': 'authentication required'}), 401
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify({'error': 'administrator access required'}), 403
    return jsonify({'services': {k: {**v, 'base_url': service_url(k)} for k,v in SERVICE_DEFINITIONS.items()},
                    'mesh': 'hmac-signed-http', 'version': 'v1'})

@bp.get('/health')
def mesh_health():
    return jsonify({'status':'ok','architecture':'microservices-ready','service_count':len(SERVICE_DEFINITIONS),
                    'instance':os.getenv('APP_INSTANCE_ID','web-unknown'),'region':os.getenv('APP_REGION','unknown')})

@bp.post('/internal/verify')
def verify_internal():
    if not verify_service_request(request):
        return jsonify({'error':'invalid service authentication'}), 401
    return jsonify({'authenticated':True,'service':request.headers.get('X-Service-Name'),
                    'request_id':request.headers.get('X-Service-Request-ID')})

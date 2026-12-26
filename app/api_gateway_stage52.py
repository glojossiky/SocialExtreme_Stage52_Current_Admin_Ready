"""Stage 52 API gateway, service discovery, routing and resilience primitives."""
import os, time, uuid
from collections import defaultdict
from flask import Blueprint, jsonify, request
from flask_login import current_user
from urllib.parse import urlparse
from app.microservices_stage51 import SERVICE_DEFINITIONS, service_url

bp = Blueprint('api_gateway_stage52', __name__, url_prefix='/gateway')

ROUTES = {name: f"/api/v1/{name}" for name in SERVICE_DEFINITIONS}
_registry = {}
_failures = defaultdict(int)
_open_until = {}


def _require_admin():
    if not current_user.is_authenticated:
        return jsonify({'error': 'authentication required'}), 401
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify({'error': 'administrator access required'}), 403
    return None


def register_service(name, base_url=None, health_path='/health', version='v1', weight=1):
    if name not in SERVICE_DEFINITIONS:
        raise ValueError('unknown service')
    resolved_url = str(base_url or service_url(name)).strip().rstrip('/')
    parsed = urlparse(resolved_url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('base_url must be a valid HTTP(S) service URL without embedded credentials')
    health_path = str(health_path or '/health')
    if not health_path.startswith('/') or '\\' in health_path:
        raise ValueError('health_path must be a path beginning with /')
    version = str(version or 'v1')[:32]
    try:
        weight = max(1, min(1000, int(weight)))
    except (TypeError, ValueError):
        raise ValueError('weight must be an integer between 1 and 1000')
    item = _registry.setdefault(name, {'instances': []})
    instance_id = os.getenv('APP_INSTANCE_ID', f'{name}-{uuid.uuid4().hex[:8]}')
    instance = {'id': instance_id, 'base_url': resolved_url, 'health_path': health_path,
                'version': version, 'weight': weight, 'registered_at': time.time(), 'healthy': True}
    item['instances'] = [x for x in item['instances'] if x['id'] != instance_id]
    item['instances'].append(instance)
    return instance


def discover(name):
    if name not in SERVICE_DEFINITIONS:
        return None
    instances = _registry.get(name, {}).get('instances', [])
    healthy = [x for x in instances if x.get('healthy', True)]
    if healthy:
        return healthy[int(time.time() * 1000) % len(healthy)]
    return {'base_url': service_url(name), 'version': SERVICE_DEFINITIONS[name]['version'], 'healthy': False}


def circuit_open(name):
    return _open_until.get(name, 0) > time.time()


def record_failure(name):
    _failures[name] += 1
    threshold = int(os.getenv('GATEWAY_CIRCUIT_FAILURE_THRESHOLD', '5'))
    if _failures[name] >= threshold:
        _open_until[name] = time.time() + int(os.getenv('GATEWAY_CIRCUIT_OPEN_SECONDS', '30'))
        _failures[name] = 0


def record_success(name):
    _failures[name] = 0
    _open_until.pop(name, None)


@bp.get('/routes')
def routes():
    return jsonify({'routes': ROUTES, 'version': 'v1', 'strategy': 'service-discovery'})


@bp.get('/registry')
def gateway_registry():
    denied = _require_admin()
    if denied: return denied
    return jsonify({'services': {k: {'definition': v, 'instances': _registry.get(k, {}).get('instances', [])}
                                 for k, v in SERVICE_DEFINITIONS.items()}})


@bp.post('/registry/<name>')
def register(name):
    denied = _require_admin()
    if denied: return denied
    data = request.get_json(silent=True) or {}
    try:
        item = register_service(name, data.get('base_url'), data.get('health_path', '/health'),
                                data.get('version', 'v1'), data.get('weight', 1))
    except ValueError as exc:
        code = 404 if str(exc) == 'unknown service' else 400
        return jsonify({'error': str(exc)}), code
    return jsonify(item), 201


@bp.get('/resolve/<name>')
def resolve(name):
    denied = _require_admin()
    if denied: return denied
    item = discover(name)
    if not item:
        return jsonify({'error': 'unknown service'}), 404
    return jsonify({'service': name, 'route': ROUTES[name], 'endpoint': item,
                    'circuit_open': circuit_open(name)})


@bp.get('/health')
def health():
    return jsonify({'status': 'ok', 'gateway': 'stage52', 'registered_services': len(_registry),
                    'routes': len(ROUTES)})

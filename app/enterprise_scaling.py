"""Stage 50 — Enterprise scaling and operations control plane.

Provides additive enterprise controls without changing user-facing business logic:
- tenant/organization context foundation
- distributed Redis-backed rate limiting
- cache invalidation helpers
- feature flags and kill switches
- service dependency status
- shard/read-replica routing metadata
- operational dashboard and metrics
- graceful maintenance mode
"""
import json, os, time
from functools import wraps
from flask import Blueprint, jsonify, request, g, current_app
from flask_login import login_required, current_user
from sqlalchemy import text
from . import db
from .models import EnterpriseTenant, EnterpriseFeatureFlag, EnterpriseIncident, now
from .production import get_redis, cache_get, cache_set

bp = Blueprint('enterprise_scaling', __name__, url_prefix='/enterprise')


def _tenant_for_user(user_id):
    return EnterpriseTenant.query.filter_by(owner_user_id=user_id, status='active').first()


def enterprise_rate_limit(name, limit=120, window=60):
    """Distributed rate limiter. Falls back safely when Redis is unavailable."""
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            r = get_redis()
            if r:
                key = f"se:rl:{name}:{request.remote_addr or 'unknown'}:{getattr(current_user, 'id', 'anon')}"
                try:
                    count = r.incr(key)
                    if count == 1:
                        r.expire(key, window)
                    if count > limit:
                        return jsonify(error='rate_limited', retry_after=window), 429
                except Exception:
                    current_app.logger.warning('distributed rate limiter unavailable', exc_info=True)
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def feature_enabled(key, default=False):
    flag = EnterpriseFeatureFlag.query.filter_by(key=key).first()
    if flag is None:
        return default
    return bool(flag.enabled)


def cache_json(key, loader, ttl=60):
    cached = cache_get(key)
    if cached:
        try:
            return json.loads(cached)
        except Exception:
            pass
    value = loader()
    cache_set(key, json.dumps(value, default=str), ttl=ttl)
    return value


def invalidate_cache(prefix):
    r = get_redis()
    if not r:
        return 0
    try:
        keys = list(r.scan_iter(match=prefix + '*', count=500))
        if keys:
            r.delete(*keys)
        return len(keys)
    except Exception:
        return 0


def maintenance_guard(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if os.getenv('MAINTENANCE_MODE', 'false').lower() == 'true' and getattr(current_user, 'role', 'user') != 'admin':
            return jsonify(error='maintenance_mode', message='Social Extreme is temporarily under maintenance.'), 503
        return fn(*args, **kwargs)
    return wrapped


@bp.get('/api/status')
@enterprise_rate_limit('status', 60, 60)
def status():
    r = get_redis()
    db_ok = True
    try:
        db.session.execute(text('SELECT 1'))
    except Exception:
        db_ok = False
    redis_ok = False
    if r:
        try: redis_ok = bool(r.ping())
        except Exception: redis_ok = False
    return jsonify({
        'service': 'social-extreme', 'stage': 50,
        'database': 'ok' if db_ok else 'error',
        'redis': 'ok' if redis_ok else ('configured_but_unavailable' if os.getenv('REDIS_URL') else 'disabled'),
        'app_instance': os.getenv('APP_INSTANCE_ID', 'local'),
        'region': os.getenv('APP_REGION', 'local'),
        'maintenance': os.getenv('MAINTENANCE_MODE', 'false').lower() == 'true',
        'timestamp': now().isoformat(),
    }), (200 if db_ok else 503)


@bp.get('/api/topology')
@login_required
@enterprise_rate_limit('topology', 30, 60)
def topology():
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    return jsonify({
        'web_instances': int(os.getenv('WEB_INSTANCES', '1')),
        'worker_concurrency': int(os.getenv('CELERY_WORKER_CONCURRENCY', '4')),
        'database_primary': bool(os.getenv('DATABASE_URL')),
        'read_replica_configured': bool(os.getenv('DATABASE_READ_URL')),
        'redis_cluster_mode': os.getenv('REDIS_CLUSTER_MODE', 'single'),
        'object_storage': os.getenv('STORAGE_PROVIDER', 'local'),
        'cdn_enabled': bool(os.getenv('CDN_BASE_URL')),
    })


@bp.get('/api/features')
@login_required
def features():
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    rows = EnterpriseFeatureFlag.query.order_by(EnterpriseFeatureFlag.key.asc()).all()
    return jsonify({'features': [{'key': x.key, 'enabled': x.enabled, 'description': x.description} for x in rows]})


@bp.post('/api/features/<key>')
@login_required
def set_feature(key):
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    data = request.get_json(silent=True) or {}
    row = EnterpriseFeatureFlag.query.filter_by(key=key).first()
    if row is None:
        row = EnterpriseFeatureFlag(key=key, description=str(data.get('description', ''))[:500])
        db.session.add(row)
    row.enabled = bool(data.get('enabled', row.enabled))
    row.updated_at = now()
    db.session.commit()
    return jsonify(key=row.key, enabled=row.enabled)


@bp.post('/api/incidents')
@login_required
def create_incident():
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    data = request.get_json(silent=True) or {}
    row = EnterpriseIncident(
        title=str(data.get('title', 'Operational incident'))[:180],
        severity=str(data.get('severity', 'medium'))[:20],
        status='open',
        details=str(data.get('details', ''))[:4000],
        created_by=current_user.id,
    )
    db.session.add(row); db.session.commit()
    return jsonify(id=row.id, status=row.status), 201


@bp.get('/api/incidents')
@login_required
def incidents():
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    rows = EnterpriseIncident.query.order_by(EnterpriseIncident.created_at.desc()).limit(100).all()
    return jsonify({'incidents': [
        {'id': x.id, 'title': x.title, 'severity': x.severity, 'status': x.status,
         'details': x.details, 'created_at': x.created_at.isoformat() if x.created_at else None}
        for x in rows]})


@bp.post('/api/cache/invalidate')
@login_required
def cache_invalidate():
    if getattr(current_user, 'role', 'user') != 'admin':
        return jsonify(error='admin_required'), 403
    prefix = str((request.get_json(silent=True) or {}).get('prefix', ''))[:180]
    if not prefix:
        return jsonify(error='prefix_required'), 400
    return jsonify(prefix=prefix, deleted=invalidate_cache(prefix))

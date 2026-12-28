"""Production infrastructure helpers for Social Extreme Stage 25.

All integrations are optional in local development. Production can enable
PostgreSQL, Redis, object storage and background workers through environment
variables without changing application code.
"""
import json, os, time, uuid, logging
from datetime import datetime, timezone
from flask import Blueprint, jsonify, g, has_request_context, request

bp = Blueprint('production', __name__)

_started = time.time()
_request_counts = {'total': 0, 'errors': 0}


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            'timestamp': datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        for key in (
            'event', 'http_method', 'http_route', 'http_status', 'duration_ms',
            'service', 'slo_name', 'availability', 'target_availability',
            'incident_id', 'alert_key', 'status', 'severity',
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if has_request_context():
            for key in ('request_id', 'trace_id', 'span_id', 'correlation_id'):
                value = getattr(g, key, None)
                if value:
                    payload[key] = value
        if record.exc_info:
            payload['exception_type'] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=True, separators=(',', ':'))


def configure_logging(app):
    level = getattr(logging, os.getenv('LOG_LEVEL', 'INFO').upper(), logging.INFO)
    logging.basicConfig(level=level, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    for handler in logging.getLogger().handlers:
        handler.setFormatter(StructuredJsonFormatter())
    app.logger.setLevel(level)


def configure_request_context(app):
    @app.before_request
    def _request_context():
        g.request_id = request.headers.get('X-Request-ID') or uuid.uuid4().hex
        _request_counts['total'] += 1

    @app.after_request
    def _request_headers(response):
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.headers.setdefault('Permissions-Policy', 'camera=(self), microphone=(self), geolocation=()')
        if os.getenv('HSTS_ENABLED', 'false').lower() == 'true':
            response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
        if response.status_code >= 500:
            _request_counts['errors'] += 1
        return response


def configure_database(app):
    url = app.config.get('SQLALCHEMY_DATABASE_URI', '')
    # This project installs psycopg 3, not psycopg2. Normalize provider-style
    # PostgreSQL URLs to the installed SQLAlchemy driver unless a driver was explicit.
    if url.startswith('postgres://'):
        url = 'postgresql+psycopg://' + url[len('postgres://'):]
    elif url.startswith('postgresql://'):
        url = 'postgresql+psycopg://' + url[len('postgresql://'):]
    elif url.startswith('postgresql+psycopg2://'):
        url = 'postgresql+psycopg://' + url[len('postgresql+psycopg2://'):]
    app.config['SQLALCHEMY_DATABASE_URI'] = url
    if url.startswith('postgresql+psycopg://'):
        app.config.setdefault('SQLALCHEMY_ENGINE_OPTIONS', {})
        opts = dict(app.config['SQLALCHEMY_ENGINE_OPTIONS'])
        opts.setdefault('pool_pre_ping', True)
        opts.setdefault('pool_recycle', 1800)
        opts.setdefault('pool_size', int(os.getenv('DB_POOL_SIZE', '20')))
        opts.setdefault('pool_timeout', int(os.getenv('DB_POOL_TIMEOUT', '30')))
        opts.setdefault('max_overflow', int(os.getenv('DB_MAX_OVERFLOW', '40')))
        opts.setdefault('pool_use_lifo', True)
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = opts


def redis_url():
    return os.getenv('REDIS_URL', '').strip()


def get_redis():
    url = redis_url()
    if not url:
        return None
    try:
        import redis
        return redis.Redis.from_url(url, decode_responses=True)
    except Exception:
        return None


def cache_get(key):
    r = get_redis()
    if not r: return None
    try: return r.get(key)
    except Exception: return None


def cache_set(key, value, ttl=300):
    r = get_redis()
    if not r: return False
    try: r.setex(key, ttl, value); return True
    except Exception: return False


def read_database_url():
    return os.getenv('DATABASE_READ_URL', '').strip()

def enterprise_runtime_config():
    return {
        'instance_id': os.getenv('APP_INSTANCE_ID', 'local'),
        'region': os.getenv('APP_REGION', 'local'),
        'web_instances': int(os.getenv('WEB_INSTANCES', '1')),
        'worker_concurrency': int(os.getenv('CELERY_WORKER_CONCURRENCY', '4')),
        'read_replica_configured': bool(read_database_url()),
        'redis_cluster_mode': os.getenv('REDIS_CLUSTER_MODE', 'single'),
        'cdn_enabled': bool(os.getenv('CDN_BASE_URL')),
    }

def storage_config():
    return {
        'provider': os.getenv('STORAGE_PROVIDER', 'local'),
        'bucket': os.getenv('STORAGE_BUCKET', ''),
        'endpoint': os.getenv('STORAGE_ENDPOINT', ''),
        'region': os.getenv('STORAGE_REGION', ''),
    }


def _liveness():
    return jsonify(service='social-extreme', status='alive', uptime_seconds=round(time.time()-_started, 2))


@bp.get('/api/health/live')
def liveness():
    return _liveness()


@bp.get('/api/health/ready')
def readiness():
    from flask import current_app
    checks = {'database': 'ok', 'redis': 'disabled', 'storage': storage_config()['provider']}
    try:
        from sqlalchemy import text
        from . import db
        db.session.execute(text('SELECT 1'))
    except Exception as exc:
        checks['database'] = 'error'
        current_app.logger.error('readiness database failure: %s', exc)
    if redis_url():
        try:
            r = get_redis(); checks['redis'] = 'ok' if r and r.ping() else 'error'
        except Exception:
            checks['redis'] = 'error'
    ok = checks['database'] == 'ok' and checks['redis'] in ('ok', 'disabled')
    return jsonify(status='ready' if ok else 'not_ready', checks=checks), (200 if ok else 503)


@bp.get('/api/health/metrics')
def metrics():
    lines = [
        '# TYPE social_extreme_requests_total counter',
        f'social_extreme_requests_total {_request_counts["total"]}',
        '# TYPE social_extreme_errors_total counter',
        f'social_extreme_errors_total {_request_counts["errors"]}',
    ]
    return ('\n'.join(lines)+'\n', 200, {'Content-Type':'text/plain; version=0.0.4'})


def register(app):
    configure_logging(app)
    configure_request_context(app)
    configure_database(app)
    app.register_blueprint(bp)

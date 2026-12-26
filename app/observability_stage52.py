"""Stage 52 distributed tracing and correlation helpers."""
import uuid
from flask import Blueprint, g, request

bp = Blueprint('observability_stage52', __name__)


def init_trace(app):
    @app.before_request
    def _trace():
        g.request_id = request.headers.get('X-Request-ID') or getattr(g, 'request_id', None) or str(uuid.uuid4())
        g.trace_id = request.headers.get('X-Trace-ID') or getattr(g, 'trace_id', None) or g.request_id
        g.correlation_id = request.headers.get('X-Correlation-ID') or getattr(g, 'correlation_id', None) or g.trace_id

    @app.after_request
    def _trace_response(response):
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
        response.headers['X-Trace-ID'] = getattr(g, 'trace_id', '')
        response.headers['X-Correlation-ID'] = getattr(g, 'correlation_id', '')
        return response


@bp.get('/enterprise/observability/trace')
def trace_info():
    return {'request_id': getattr(g, 'request_id', None), 'trace_id': getattr(g, 'trace_id', None),
            'correlation_id': getattr(g, 'correlation_id', None)}

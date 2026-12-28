"""Stage 52 distributed tracing and correlation helpers."""
import uuid
from flask import Blueprint, g, request

bp = Blueprint('observability_stage52', __name__)


def init_trace(app):
    @app.before_request
    def _trace():
        traceparent = request.headers.get('traceparent', '').split('-')
        w3c_trace_id = None
        if (
            len(traceparent) == 4
            and traceparent[0] == '00'
            and len(traceparent[1]) == 32
            and len(traceparent[2]) == 16
            and len(traceparent[3]) == 2
        ):
            try:
                int(''.join(traceparent[1:]), 16)
                if int(traceparent[1], 16) != 0 and int(traceparent[2], 16) != 0:
                    w3c_trace_id = traceparent[1].lower()
            except ValueError:
                pass
        g.request_id = request.headers.get('X-Request-ID') or getattr(g, 'request_id', None) or str(uuid.uuid4())
        g.trace_id = request.headers.get('X-Trace-ID') or w3c_trace_id or getattr(g, 'trace_id', None) or g.request_id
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
            'span_id': getattr(g, 'span_id', None),
            'correlation_id': getattr(g, 'correlation_id', None)}

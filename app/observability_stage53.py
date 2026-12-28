"""Stage 53 operational observability, SLOs, uptime checks, and incidents."""
import hashlib
import hmac
import json
import os
import threading
import time
from collections import defaultdict, deque
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import click
from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from flask import Blueprint, abort, current_app, flash, g, has_request_context, jsonify, redirect, render_template, request, url_for
from flask.signals import got_request_exception
from flask_login import current_user
from redis.exceptions import RedisError
from sqlalchemy import desc, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import db
from .models import (
    AuditLog,
    OperationalErrorGroup,
    OperationalIncident,
    OperationalIncidentEvent,
    OperationalSLO,
    OperationalUptimeCheck,
    now,
)
from .production import get_redis, redis_url

bp = Blueprint('observability_stage53', __name__, url_prefix='/enterprise/observability')

_METRIC_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)
_metrics_lock = threading.Lock()
_slo_lock = threading.Lock()
_request_totals = defaultdict(int)
_duration_buckets = defaultdict(int)
_duration_sums = defaultdict(float)
_recent_requests = deque(maxlen=20000)
_last_slo_evaluation = 0.0
_tracer_provider = None


def _prometheus_escape(value):
    return str(value).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def _otlp_traces_endpoint():
    traces_endpoint = os.getenv('OTEL_EXPORTER_OTLP_TRACES_ENDPOINT', '').strip()
    if traces_endpoint:
        return traces_endpoint
    base_endpoint = os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT', '').strip()
    return f'{base_endpoint.rstrip("/")}/v1/traces' if base_endpoint else ''


def _admin_only():
    if not current_user.is_authenticated:
        abort(401)
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)


def _mutation_response(payload, status_code=200, message=''):
    if request.is_json:
        return jsonify(payload), status_code
    if message:
        flash(message, 'error' if status_code >= 400 else 'success')
    return redirect(url_for('observability_stage53.dashboard'))


@bp.before_request
def _protect_operations():
    if request.endpoint == 'observability_stage53.prometheus_metrics':
        return
    _admin_only()


def _sample_snapshot(service, window_minutes):
    cutoff = time.time() - window_minutes * 60
    with _metrics_lock:
        return [
            sample for sample in _recent_requests
            if sample[0] >= cutoff and sample[3] == service
        ]


def _slo_snapshot(slo):
    samples = _sample_snapshot(slo.service, slo.window_minutes)
    total = len(samples)
    if not total:
        return {
            'requests': 0,
            'availability': None,
            'latency_compliance': None,
            'error_budget_remaining_pct': None,
            'state': 'no_data',
        }

    successful = sum(1 for sample in samples if sample[1])
    availability = successful / total
    latency_compliance = None
    if slo.target_latency_ms > 0:
        latency_limit = slo.target_latency_ms / 1000
        latency_compliance = sum(
            1 for sample in samples if sample[1] and sample[2] <= latency_limit
        ) / total
    allowed_error_rate = 1 - slo.target_availability
    observed_error_rate = 1 - availability
    if allowed_error_rate == 0:
        budget_remaining = 100.0 if observed_error_rate == 0 else 0.0
    else:
        budget_remaining = max(
            0.0,
            min(100.0, (allowed_error_rate - observed_error_rate) / allowed_error_rate * 100),
        )
    return {
        'requests': total,
        'availability': round(availability, 6),
        'latency_compliance': round(latency_compliance, 6) if latency_compliance is not None else None,
        'error_budget_remaining_pct': round(budget_remaining, 2),
        'state': 'meeting' if (
            availability >= slo.target_availability
            and (latency_compliance is None or latency_compliance >= slo.target_availability)
        ) else 'breached',
    }


def _evaluate_slo_alerts():
    global _last_slo_evaluation
    current_time = time.monotonic()
    with _slo_lock:
        if current_time - _last_slo_evaluation < 10:
            return
        _last_slo_evaluation = current_time

    session = Session(db.engine)
    try:
        changed = False
        objectives = session.query(OperationalSLO).filter_by(enabled=True).all()
        for objective in objectives:
            snapshot = _slo_snapshot(objective)
            if snapshot['requests'] < objective.minimum_requests or snapshot['availability'] is None:
                continue

            alert_key = f'slo:{objective.id}'
            active = session.query(OperationalIncident).filter(
                OperationalIncident.alert_key == alert_key,
                OperationalIncident.status.in_(('open', 'acknowledged')),
            ).first()
            breached = snapshot['state'] == 'breached'
            if breached and active is None:
                incident = OperationalIncident(
                    title=f'SLO breach: {objective.name}'[:180],
                    service=objective.service,
                    severity='critical' if snapshot['availability'] < objective.target_availability - 0.02 else 'warning',
                    status='open',
                    source='slo',
                    alert_key=alert_key,
                    details=(
                        f"Availability is {snapshot['availability']:.2%}"
                        + (
                            f" and latency compliance is {snapshot['latency_compliance']:.2%}"
                            if snapshot['latency_compliance'] is not None else ''
                        )
                        + f"; target is {objective.target_availability:.2%} over {objective.window_minutes} minutes."
                    ),
                )
                session.add(incident)
                session.flush()
                session.add(OperationalIncidentEvent(
                    incident_id=incident.id,
                    event_type='opened',
                    details='Automatically opened after the configured SLO was breached.',
                ))
                session.add(AuditLog(
                    action='slo_breach_detected',
                    target_type='operational_incident',
                    target_id=incident.id,
                    details=f'SLO {objective.name} fell below its availability target.',
                ))
                current_app.logger.warning(
                    'slo_alert_opened',
                    extra={
                        'event': 'slo_alert_opened',
                        'service': objective.service,
                        'slo_name': objective.name,
                        'availability': snapshot['availability'],
                        'target_availability': objective.target_availability,
                        'incident_id': incident.id,
                        'alert_key': alert_key,
                        'severity': incident.severity,
                    },
                )
                changed = True
            elif not breached and active is not None:
                active.status = 'resolved'
                active.updated_at = now()
                active.resolved_at = now()
                session.add(OperationalIncidentEvent(
                    incident_id=active.id,
                    event_type='resolved',
                    details='Automatically resolved after the SLO returned to target.',
                ))
                session.add(AuditLog(
                    action='slo_breach_resolved',
                    target_type='operational_incident',
                    target_id=active.id,
                    details=f'SLO {objective.name} returned to its availability target.',
                ))
                current_app.logger.info(
                    'slo_alert_resolved',
                    extra={
                        'event': 'slo_alert_resolved',
                        'service': objective.service,
                        'slo_name': objective.name,
                        'incident_id': active.id,
                        'alert_key': alert_key,
                        'status': 'resolved',
                    },
                )
                changed = True
        if changed:
            session.commit()
    except SQLAlchemyError:
        session.rollback()
        current_app.logger.exception('SLO alert evaluation failed')
    finally:
        session.close()


def init_observability(app):
    global _tracer_provider
    if _tracer_provider is None:
        resource = Resource.create({
            'service.name': os.getenv('OTEL_SERVICE_NAME', os.getenv('SERVICE_NAME', 'social-extreme')),
            'service.instance.id': os.getenv('APP_INSTANCE_ID', 'local'),
            'deployment.environment.name': app.config.get('APP_ENV', 'development'),
        })
        _tracer_provider = TracerProvider(resource=resource)
        otlp_endpoint = _otlp_traces_endpoint()
        if otlp_endpoint:
            _tracer_provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint))
            )
        trace.set_tracer_provider(_tracer_provider)
    app.extensions['stage53_tracer'] = trace.get_tracer('social_extreme.observability')

    raw_targets = os.getenv('UPTIME_CHECKS', '[]')
    try:
        targets = json.loads(raw_targets)
    except json.JSONDecodeError as exc:
        raise RuntimeError('UPTIME_CHECKS must be a JSON array of service/url objects.') from exc
    if not isinstance(targets, list):
        raise RuntimeError('UPTIME_CHECKS must be a JSON array of service/url objects.')
    seen_services = set()
    for target in targets:
        if not isinstance(target, dict):
            raise RuntimeError('Each UPTIME_CHECKS entry must be an object.')
        service = target.get('service')
        if isinstance(service, str):
            service = service.strip()
        url = target.get('url')
        try:
            parts = urlsplit(url) if isinstance(url, str) else None
        except ValueError as exc:
            raise RuntimeError('UPTIME_CHECKS contains a malformed URL.') from exc
        if (
            not isinstance(service, str)
            or not service.strip()
            or len(service) > 100
            or service in seen_services
            or parts is None
            or parts.scheme not in ('http', 'https')
            or not parts.netloc
        ):
            raise RuntimeError('UPTIME_CHECKS entries need unique service names and absolute HTTP(S) URLs.')
        target['service'] = service
        seen_services.add(service)
    app.config['STAGE53_UPTIME_CHECKS'] = targets

    @app.before_request
    def _start_observation():
        g.observability_started_at = time.perf_counter()
        parent_context = TraceContextTextMapPropagator().extract(request.headers)
        span = app.extensions['stage53_tracer'].start_span(
            f'{request.method} {request.endpoint or "unmatched"}',
            context=parent_context,
            kind=SpanKind.SERVER,
            attributes={
                'http.request.method': request.method,
                'http.route': request.endpoint or 'unmatched',
                'social_extreme.request_id': str(getattr(g, 'request_id', '')),
                'social_extreme.correlation_id': str(getattr(g, 'correlation_id', '')),
            },
        )
        g.stage53_span = span
        g.stage53_span_context_token = otel_context.attach(trace.set_span_in_context(span, parent_context))
        span_context = span.get_span_context()
        if not request.headers.get('X-Trace-ID'):
            g.trace_id = f'{span_context.trace_id:032x}'
        g.span_id = f'{span_context.span_id:016x}'

    @app.after_request
    def _record_observation(response):
        elapsed = max(0.0, time.perf_counter() - getattr(g, 'observability_started_at', time.perf_counter()))
        endpoint = request.endpoint or 'unmatched'
        status = response.status_code
        service = os.getenv('SERVICE_NAME', 'social-extreme')
        label = (endpoint, str(status))
        with _metrics_lock:
            _request_totals[label] += 1
            _duration_sums[endpoint] += elapsed
            for bucket in _METRIC_BUCKETS:
                if elapsed <= bucket:
                    _duration_buckets[(endpoint, bucket)] += 1
            _recent_requests.append((time.time(), status < 500, elapsed, service))
        current_app.logger.info(
            'http_request',
            extra={
                'event': 'http_request',
                'http_method': request.method,
                'http_route': endpoint,
                'http_status': status,
                'duration_ms': round(elapsed * 1000, 2),
            },
        )
        span = getattr(g, 'stage53_span', None)
        if span is not None:
            span.set_attribute('http.response.status_code', status)
            if status >= 500:
                span.set_status(Status(StatusCode.ERROR, f'HTTP {status}'))
            span.end()
            otel_context.detach(g.stage53_span_context_token)
        _evaluate_slo_alerts()
        return response

    def capture_exception(sender, exception, **extra):
        if not has_request_context():
            return
        span = getattr(g, 'stage53_span', None)
        if span is not None:
            span.set_status(Status(StatusCode.ERROR, type(exception).__name__))
        error_type = f'{type(exception).__module__}.{type(exception).__name__}'[:180]
        endpoint = (request.endpoint or 'unmatched')[:180]
        fingerprint = hashlib.sha256(f'{error_type}:{endpoint}'.encode('utf-8')).hexdigest()
        try:
            db.session.rollback()
            error_group = OperationalErrorGroup.query.filter_by(fingerprint=fingerprint).first()
            current_time = now()
            if error_group is None:
                error_group = OperationalErrorGroup(
                    fingerprint=fingerprint,
                    error_type=error_type,
                    endpoint=endpoint,
                    request_id=str(getattr(g, 'request_id', ''))[:100],
                    trace_id=str(getattr(g, 'trace_id', ''))[:100],
                    first_seen=current_time,
                    last_seen=current_time,
                )
                db.session.add(error_group)
            else:
                error_group.occurrence_count += 1
                error_group.last_seen = current_time
                error_group.request_id = str(getattr(g, 'request_id', ''))[:100]
                error_group.trace_id = str(getattr(g, 'trace_id', ''))[:100]
                error_group.resolved_at = None
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            sender.logger.exception('Could not persist an operational error event')

    got_request_exception.connect(capture_exception, sender=app, weak=False)

    @app.cli.command('observability-check-uptime')
    def check_uptime():
        """Run configured Stage 53 uptime probes once."""
        results = _run_uptime_checks()
        click.echo(json.dumps(results, separators=(',', ':')))
        if any(item['status'] != 'up' for item in results):
            raise click.ClickException('One or more configured uptime checks failed.')


def _run_uptime_checks():
    results = []
    timeout = float(os.getenv('UPTIME_CHECK_TIMEOUT_SECONDS', '3'))
    if not 0.1 <= timeout <= 30:
        raise RuntimeError('UPTIME_CHECK_TIMEOUT_SECONDS must be between 0.1 and 30.')
    for target in current_app.config.get('STAGE53_UPTIME_CHECKS', []):
        started = time.perf_counter()
        status = 'down'
        status_code = None
        details = ''
        try:
            probe = Request(target['url'], headers={'User-Agent': 'SocialExtreme-Uptime/53'})
            with urlopen(probe, timeout=timeout) as response:
                status_code = response.status
                status = 'up' if 200 <= response.status < 400 else 'down'
                if status == 'down':
                    details = f'HTTP {response.status}'
        except HTTPError as exc:
            status_code = exc.code
            details = f'HTTP {exc.code}'
        except (URLError, TimeoutError, OSError) as exc:
            details = type(exc).__name__
        latency_ms = round((time.perf_counter() - started) * 1000)
        db.session.add(OperationalUptimeCheck(
            service=target['service'],
            status=status,
            status_code=status_code,
            latency_ms=latency_ms,
            details=details[:500],
        ))
        results.append({
            'service': target['service'],
            'status': status,
            'status_code': status_code,
            'latency_ms': latency_ms,
            'details': details,
            'checked_at': now().isoformat(),
        })
        active = OperationalIncident.query.filter(
            OperationalIncident.alert_key == f"uptime:{target['service']}",
            OperationalIncident.status.in_(('open', 'acknowledged')),
        ).first()
        if status == 'down' and active is None:
            incident = OperationalIncident(
                title=f"Uptime alert: {target['service']}"[:180],
                service=target['service'],
                severity='critical',
                status='open',
                source='uptime',
                alert_key=f"uptime:{target['service']}",
                details=f"Configured uptime probe failed: {details or 'unexpected HTTP response'}.",
            )
            db.session.add(incident)
            db.session.flush()
            db.session.add(OperationalIncidentEvent(
                incident_id=incident.id,
                event_type='opened',
                details='Automatically opened after an uptime probe failed.',
            ))
            db.session.add(AuditLog(
                action='uptime_alert_opened',
                target_type='operational_incident',
                target_id=incident.id,
                details=f"Uptime probe failed for {target['service']}.",
            ))
            current_app.logger.error(
                'uptime_alert_opened',
                extra={
                    'event': 'uptime_alert_opened',
                    'service': target['service'],
                    'incident_id': incident.id,
                    'alert_key': f"uptime:{target['service']}",
                    'status': 'down',
                    'severity': 'critical',
                },
            )
        elif status == 'up' and active is not None:
            active.status = 'resolved'
            active.updated_at = now()
            active.resolved_at = now()
            db.session.add(OperationalIncidentEvent(
                incident_id=active.id,
                event_type='resolved',
                details='Automatically resolved after a successful uptime probe.',
            ))
            db.session.add(AuditLog(
                action='uptime_alert_resolved',
                target_type='operational_incident',
                target_id=active.id,
                details=f"Uptime probe recovered for {target['service']}.",
            ))
            current_app.logger.info(
                'uptime_alert_resolved',
                extra={
                    'event': 'uptime_alert_resolved',
                    'service': target['service'],
                    'incident_id': active.id,
                    'alert_key': f"uptime:{target['service']}",
                    'status': 'up',
                },
            )
    db.session.commit()
    return results


def _service_status():
    checks = [{
        'service': os.getenv('SERVICE_NAME', 'social-extreme'),
        'status': 'up',
        'details': 'Flask application is serving requests.',
    }]
    try:
        db.session.execute(text('SELECT 1'))
        checks.append({'service': 'database', 'status': 'up', 'details': 'Connection check succeeded.'})
    except SQLAlchemyError:
        db.session.rollback()
        checks.append({'service': 'database', 'status': 'down', 'details': 'Connection check failed.'})
    if redis_url():
        try:
            client = get_redis()
            if client and client.ping():
                checks.append({'service': 'redis', 'status': 'up', 'details': 'Connection check succeeded.'})
            else:
                checks.append({'service': 'redis', 'status': 'down', 'details': 'Connection check failed.'})
        except RedisError:
            checks.append({'service': 'redis', 'status': 'down', 'details': 'Connection check failed.'})
    else:
        checks.append({'service': 'redis', 'status': 'disabled', 'details': 'REDIS_URL is not configured.'})
    return checks


def _metric_snapshot():
    with _metrics_lock:
        return {
            'requests': sum(_request_totals.values()),
            'errors': sum(count for (_, status), count in _request_totals.items() if int(status) >= 500),
            'routes': len({route for route, _ in _request_totals}),
        }


def _dashboard_data():
    objectives = OperationalSLO.query.order_by(OperationalSLO.service, OperationalSLO.name).all()
    incidents = OperationalIncident.query.order_by(desc(OperationalIncident.created_at)).limit(50).all()
    errors = OperationalErrorGroup.query.order_by(desc(OperationalErrorGroup.last_seen)).limit(20).all()
    uptime = OperationalUptimeCheck.query.order_by(desc(OperationalUptimeCheck.checked_at)).limit(50).all()
    audits = AuditLog.query.filter(AuditLog.target_type.in_((
        'operational_incident', 'operational_slo', 'operational_error',
    ))).order_by(desc(AuditLog.created_at)).limit(20).all()
    return {
        'services': _service_status(),
        'metrics': _metric_snapshot(),
        'slos': [{'objective': item, 'snapshot': _slo_snapshot(item)} for item in objectives],
        'incidents': incidents,
        'errors': errors,
        'uptime_checks': uptime,
        'audit_events': audits,
    }


@bp.get('/')
def dashboard():
    data = _dashboard_data()
    return render_template('observability_stage53.html', **data)


@bp.get('/api/overview')
def overview():
    data = _dashboard_data()
    return jsonify({
        'services': data['services'],
        'metrics': data['metrics'],
        'slos': [{
            'id': row['objective'].id,
            'name': row['objective'].name,
            'service': row['objective'].service,
            'target_availability': row['objective'].target_availability,
            'target_latency_ms': row['objective'].target_latency_ms,
            'window_minutes': row['objective'].window_minutes,
            **row['snapshot'],
        } for row in data['slos']],
        'incidents': [{
            'id': item.id,
            'title': item.title,
            'service': item.service,
            'severity': item.severity,
            'status': item.status,
            'source': item.source,
            'created_at': item.created_at.isoformat(),
        } for item in data['incidents']],
        'errors': [{
            'id': item.id,
            'error_type': item.error_type,
            'endpoint': item.endpoint,
            'occurrence_count': item.occurrence_count,
            'last_seen': item.last_seen.isoformat(),
            'resolved': item.resolved_at is not None,
        } for item in data['errors']],
        'uptime_checks': [{
            'service': item.service,
            'status': item.status,
            'status_code': item.status_code,
            'latency_ms': item.latency_ms,
            'checked_at': item.checked_at.isoformat(),
        } for item in data['uptime_checks']],
    })


@bp.get('/metrics')
def prometheus_metrics():
    token = os.getenv('OBSERVABILITY_METRICS_TOKEN', '')
    if token:
        expected = f'Bearer {token}'
        if not hmac.compare_digest(request.headers.get('Authorization', ''), expected):
            abort(401)
    else:
        _admin_only()

    with _metrics_lock:
        totals = dict(_request_totals)
        buckets = dict(_duration_buckets)
        sums = dict(_duration_sums)
    lines = [
        '# HELP social_extreme_http_requests_total Total HTTP requests handled by this process.',
        '# TYPE social_extreme_http_requests_total counter',
    ]
    for (route, status), count in sorted(totals.items()):
        lines.append(
            f'social_extreme_http_requests_total{{route="{_prometheus_escape(route)}",status="{status}"}} {count}'
        )
    lines.extend([
        '# HELP social_extreme_http_request_duration_seconds HTTP request duration.',
        '# TYPE social_extreme_http_request_duration_seconds histogram',
    ])
    routes = sorted({route for route, _ in totals})
    for route in routes:
        for bucket in _METRIC_BUCKETS:
            cumulative = buckets.get((route, bucket), 0)
            lines.append(
                f'social_extreme_http_request_duration_seconds_bucket{{route="{_prometheus_escape(route)}",le="{bucket:g}"}} {cumulative}'
            )
        count = sum(value for (name, _), value in totals.items() if name == route)
        lines.append(
            f'social_extreme_http_request_duration_seconds_bucket{{route="{_prometheus_escape(route)}",le="+Inf"}} {count}'
        )
        lines.append(f'social_extreme_http_request_duration_seconds_sum{{route="{_prometheus_escape(route)}"}} {sums.get(route, 0):.6f}')
        lines.append(f'social_extreme_http_request_duration_seconds_count{{route="{_prometheus_escape(route)}"}} {count}')
    return ('\n'.join(lines) + '\n', 200, {'Content-Type': 'text/plain; version=0.0.4; charset=utf-8'})


@bp.get('/api/incidents')
def list_incidents():
    rows = OperationalIncident.query.order_by(desc(OperationalIncident.created_at)).limit(100).all()
    return jsonify({'incidents': [{
        'id': row.id,
        'title': row.title,
        'service': row.service,
        'severity': row.severity,
        'status': row.status,
        'source': row.source,
        'details': row.details,
        'created_at': row.created_at.isoformat(),
        'events': [{
            'event_type': event.event_type,
            'details': event.details,
            'created_at': event.created_at.isoformat(),
        } for event in row.events],
    } for row in rows]})


@bp.post('/api/incidents')
def create_incident():
    data = request.get_json(silent=True) or request.form
    title = str(data.get('title', '')).strip()
    service = str(data.get('service', '')).strip()
    severity = str(data.get('severity', 'warning')).strip().lower()
    details = str(data.get('details', '')).strip()
    if not title or len(title) > 180 or not service or len(service) > 80:
        return _mutation_response({'error': 'title_and_service_required'}, 400, 'Title and service are required.')
    if severity not in {'critical', 'high', 'warning', 'info'}:
        return _mutation_response({'error': 'invalid_severity'}, 400, 'Choose a valid incident severity.')
    incident = OperationalIncident(
        title=title,
        service=service,
        severity=severity,
        status='open',
        source='manual',
        details=details[:4000],
        created_by=current_user.id,
    )
    db.session.add(incident)
    db.session.flush()
    db.session.add(OperationalIncidentEvent(
        incident_id=incident.id,
        actor_id=current_user.id,
        event_type='opened',
        details='Incident created.',
    ))
    db.session.add(AuditLog(
        actor_id=current_user.id,
        action='operational_incident_created',
        target_type='operational_incident',
        target_id=incident.id,
        details=f'Created {severity} incident for {service}.',
        ip_address=request.remote_addr or '',
    ))
    db.session.commit()
    return _mutation_response(
        {'id': incident.id, 'status': incident.status}, 201, 'Incident opened.'
    )


@bp.post('/api/incidents/<int:incident_id>/status')
def update_incident(incident_id):
    data = request.get_json(silent=True) or request.form
    status = str(data.get('status', '')).strip().lower()
    if status not in {'open', 'acknowledged', 'resolved'}:
        return _mutation_response({'error': 'invalid_status'}, 400, 'Choose a valid incident status.')
    incident = db.session.get(OperationalIncident, incident_id) or abort(404)
    previous_status = incident.status
    incident.status = status
    incident.updated_at = now()
    incident.resolved_at = now() if status == 'resolved' else None
    db.session.add(OperationalIncidentEvent(
        incident_id=incident.id,
        actor_id=current_user.id,
        event_type='status_changed',
        details=f'Status changed from {previous_status} to {status}.',
    ))
    db.session.add(AuditLog(
        actor_id=current_user.id,
        action='operational_incident_status_changed',
        target_type='operational_incident',
        target_id=incident.id,
        details=f'Status changed from {previous_status} to {status}.',
        ip_address=request.remote_addr or '',
    ))
    db.session.commit()
    return _mutation_response(
        {'id': incident.id, 'status': incident.status}, 200, f'Incident marked {status}.'
    )


@bp.get('/api/slos')
def list_slos():
    rows = OperationalSLO.query.order_by(OperationalSLO.service, OperationalSLO.name).all()
    return jsonify({'slos': [{
        'id': row.id,
        'name': row.name,
        'service': row.service,
        'target_availability': row.target_availability,
        'target_latency_ms': row.target_latency_ms,
        'window_minutes': row.window_minutes,
        'minimum_requests': row.minimum_requests,
        'enabled': row.enabled,
        **_slo_snapshot(row),
    } for row in rows]})


@bp.post('/api/slos')
def create_slo():
    data = request.get_json(silent=True) or request.form
    name = str(data.get('name', '')).strip()
    service = str(data.get('service', '')).strip()
    try:
        target = float(data.get('target_availability', 0.999))
        latency = int(data.get('target_latency_ms', 0))
        window = int(data.get('window_minutes', 60))
        minimum_requests = int(data.get('minimum_requests', 10))
    except (TypeError, ValueError):
        return _mutation_response(
            {'error': 'invalid_numeric_slo_setting'}, 400, 'SLO numeric settings must be valid numbers.'
        )
    if not name or len(name) > 120 or not service or len(service) > 80:
        return _mutation_response({'error': 'name_and_service_required'}, 400, 'Name and service are required.')
    if not 0 < target <= 1 or not 0 <= latency <= 600000:
        return _mutation_response({'error': 'invalid_slo_target'}, 400, 'SLO targets are outside the supported range.')
    if not 1 <= window <= 43200 or not 1 <= minimum_requests <= 1000000:
        return _mutation_response(
            {'error': 'invalid_slo_window_or_minimum_requests'}, 400, 'SLO window or minimum request count is invalid.'
        )
    if OperationalSLO.query.filter_by(name=name, service=service).first():
        return _mutation_response({'error': 'slo_already_exists'}, 409, 'An SLO with that name already exists for this service.')
    objective = OperationalSLO(
        name=name,
        service=service,
        target_availability=target,
        target_latency_ms=latency,
        window_minutes=window,
        minimum_requests=minimum_requests,
        created_by=current_user.id,
    )
    db.session.add(objective)
    db.session.add(AuditLog(
        actor_id=current_user.id,
        action='operational_slo_created',
        target_type='operational_slo',
        details=f'Created SLO {name} for {service} with target {target:.5f}.',
        ip_address=request.remote_addr or '',
    ))
    db.session.commit()
    return _mutation_response(
        {'id': objective.id, 'name': objective.name, 'service': objective.service},
        201,
        'SLO created.',
    )


@bp.post('/api/slos/<int:slo_id>/enabled')
def set_slo_enabled(slo_id):
    data = request.get_json(silent=True) or request.form
    enabled_value = data.get('enabled')
    enabled = enabled_value is True or str(enabled_value).lower() in {'true', '1', 'yes', 'on'}
    objective = db.session.get(OperationalSLO, slo_id) or abort(404)
    objective.enabled = enabled
    objective.updated_at = now()
    db.session.add(AuditLog(
        actor_id=current_user.id,
        action='operational_slo_toggled',
        target_type='operational_slo',
        target_id=objective.id,
        details=f'SLO {objective.name} enabled={enabled}.',
        ip_address=request.remote_addr or '',
    ))
    db.session.commit()
    return _mutation_response(
        {'id': objective.id, 'enabled': objective.enabled},
        200,
        f'SLO {"enabled" if enabled else "disabled"}.',
    )


@bp.post('/api/uptime/check')
def run_uptime_checks():
    results = _run_uptime_checks()
    status = 200 if all(item['status'] == 'up' for item in results) else 503
    return _mutation_response(
        {'results': results},
        status,
        'Uptime checks completed.' if status == 200 else 'One or more uptime checks failed.',
    )


@bp.post('/api/errors/<int:error_id>/resolve')
def resolve_error(error_id):
    error_group = db.session.get(OperationalErrorGroup, error_id) or abort(404)
    error_group.resolved_at = now()
    db.session.add(AuditLog(
        actor_id=current_user.id,
        action='operational_error_resolved',
        target_type='operational_error',
        target_id=error_group.id,
        details=f'Resolved error group {error_group.fingerprint[:12]}.',
        ip_address=request.remote_addr or '',
    ))
    db.session.commit()
    return _mutation_response({'id': error_group.id, 'resolved': True}, 200, 'Error group resolved.')


def register(app):
    init_observability(app)
    app.register_blueprint(bp)

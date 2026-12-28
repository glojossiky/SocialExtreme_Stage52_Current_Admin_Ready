import os
import time
import unittest
from urllib.error import URLError
from unittest.mock import patch

from app import create_app, db
from app import observability_stage53
from app.models import AuditLog, OperationalErrorGroup, OperationalIncident, OperationalUptimeCheck, User


class Stage53ObservabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = patch.dict(os.environ, {
            'APP_ENV': 'development',
            'DATABASE_URL': 'sqlite://',
            'SECRET_KEY': 'stage53-test-secret',
            'UPTIME_CHECKS': '[]',
        })
        cls.environment.start()
        cls.app = create_app()
        cls.app.config.update(TESTING=False, WTF_CSRF_ENABLED=False)

        @cls.app.get('/__stage53_test_error')
        def _test_error():
            raise RuntimeError('message must not be persisted')

        with cls.app.app_context():
            user = User(username='stage53-test-admin', email='stage53-test@example.invalid', role='admin')
            user.set_password('temporary-test-password')
            db.session.add(user)
            db.session.commit()
            cls.admin_id = user.id

    @classmethod
    def tearDownClass(cls):
        cls.environment.stop()

    def admin_client(self):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session['_user_id'] = str(self.admin_id)
            session['_fresh'] = True
        return client

    def test_admin_gate_and_w3c_trace_context(self):
        self.assertEqual(
            self.app.test_client().get('/enterprise/observability/api/overview').status_code,
            401,
        )
        response = self.admin_client().get(
            '/enterprise/observability/trace',
            headers={'traceparent': '00-0123456789abcdef0123456789abcdef-0123456789abcdef-01'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['trace_id'], '0123456789abcdef0123456789abcdef')
        self.assertEqual(len(response.json['span_id']), 16)

    def test_otlp_global_endpoint_uses_trace_export_path(self):
        with patch.dict(os.environ, {
            'OTEL_EXPORTER_OTLP_ENDPOINT': 'https://collector.example.invalid/otel/',
        }, clear=True):
            self.assertEqual(
                observability_stage53._otlp_traces_endpoint(),
                'https://collector.example.invalid/otel/v1/traces',
            )
        with patch.dict(os.environ, {
            'OTEL_EXPORTER_OTLP_ENDPOINT': 'https://collector.example.invalid/otel/',
            'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT': 'https://collector.example.invalid/custom/traces',
        }, clear=True):
            self.assertEqual(
                observability_stage53._otlp_traces_endpoint(),
                'https://collector.example.invalid/custom/traces',
            )

    def test_slo_incident_and_audit_workflow(self):
        client = self.admin_client()
        slo_data = {
            'name': 'availability',
            'service': 'social-extreme',
            'target_availability': 0.999,
            'window_minutes': 5,
            'minimum_requests': 10,
        }
        created_slo = client.post('/enterprise/observability/api/slos', json=slo_data)
        self.assertEqual(created_slo.status_code, 201)
        self.assertEqual(client.post('/enterprise/observability/api/slos', json=slo_data).status_code, 409)
        self.assertEqual(
            client.post('/enterprise/observability/api/slos', json={
                **slo_data, 'name': 'invalid', 'target_availability': 2,
            }).status_code,
            400,
        )

        created_incident = client.post('/enterprise/observability/api/incidents', json={
            'title': 'Test incident',
            'service': 'social-extreme',
            'severity': 'warning',
        })
        self.assertEqual(created_incident.status_code, 201)
        incident_id = created_incident.json['id']
        updated = client.post(
            f'/enterprise/observability/api/incidents/{incident_id}/status',
            json={'status': 'acknowledged'},
        )
        self.assertEqual(updated.json['status'], 'acknowledged')
        with self.app.app_context():
            self.assertGreaterEqual(
                AuditLog.query.filter_by(target_type='operational_incident').count(),
                2,
            )

    def test_metrics_token_and_error_group_capture(self):
        client = self.admin_client()
        with patch.dict(os.environ, {'OBSERVABILITY_METRICS_TOKEN': 'scrape-test-token'}):
            self.assertEqual(client.get('/enterprise/observability/metrics').status_code, 401)
            metrics = client.get(
                '/enterprise/observability/metrics',
                headers={'Authorization': 'Bearer scrape-test-token'},
            )
            self.assertEqual(metrics.status_code, 200)
            self.assertIn(b'social_extreme_http_requests_total', metrics.data)
            self.assertIn(b'le="+Inf"', metrics.data)

        failure = client.get('/__stage53_test_error')
        self.assertEqual(failure.status_code, 500)
        with self.app.app_context():
            group = OperationalErrorGroup.query.filter_by(error_type='builtins.RuntimeError').one()
            self.assertEqual(group.occurrence_count, 1)
            self.assertTrue(group.request_id)
            self.assertNotIn('must not be persisted', group.error_type)

    def test_slo_breach_opens_and_recovery_resolves_incident(self):
        client = self.admin_client()
        created = client.post('/enterprise/observability/api/slos', json={
            'name': 'synthetic-availability',
            'service': 'synthetic-service',
            'target_availability': 0.99,
            'window_minutes': 5,
            'minimum_requests': 1,
        })
        self.assertEqual(created.status_code, 201)
        with observability_stage53._metrics_lock:
            observability_stage53._recent_requests.clear()
            observability_stage53._recent_requests.append(
                (time.time(), False, 0.01, 'synthetic-service')
            )
        observability_stage53._last_slo_evaluation = 0
        with self.app.app_context():
            observability_stage53._evaluate_slo_alerts()
            incident = OperationalIncident.query.filter_by(
                alert_key=f"slo:{created.json['id']}"
            ).one()
            self.assertEqual(incident.status, 'open')
            incident_id = incident.id

        with observability_stage53._metrics_lock:
            observability_stage53._recent_requests.clear()
            observability_stage53._recent_requests.append(
                (time.time(), True, 0.01, 'synthetic-service')
            )
        observability_stage53._last_slo_evaluation = 0
        with self.app.app_context():
            observability_stage53._evaluate_slo_alerts()
            incident = db.session.get(OperationalIncident, incident_id)
            self.assertEqual(incident.status, 'resolved')

    def test_uptime_probe_opens_and_recovers_incident(self):
        class ProbeResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

        self.app.config['STAGE53_UPTIME_CHECKS'] = [{
            'service': 'synthetic-uptime',
            'url': 'https://monitor.example.invalid/health',
        }]
        with patch('app.observability_stage53.urlopen', return_value=ProbeResponse()):
            with self.app.app_context():
                success = observability_stage53._run_uptime_checks()
                self.assertEqual(success[0]['status'], 'up')
                self.assertEqual(OperationalUptimeCheck.query.count(), 1)

        with patch('app.observability_stage53.urlopen', side_effect=URLError('offline')):
            with self.app.app_context():
                failed = observability_stage53._run_uptime_checks()
                self.assertEqual(failed[0]['status'], 'down')
                incident = OperationalIncident.query.filter_by(
                    alert_key='uptime:synthetic-uptime'
                ).one()
                self.assertEqual(incident.status, 'open')
                incident_id = incident.id

        with patch('app.observability_stage53.urlopen', return_value=ProbeResponse()):
            with self.app.app_context():
                observability_stage53._run_uptime_checks()
                incident = db.session.get(OperationalIncident, incident_id)
                self.assertEqual(incident.status, 'resolved')


if __name__ == '__main__':
    unittest.main()

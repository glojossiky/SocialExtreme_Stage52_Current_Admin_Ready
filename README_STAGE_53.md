# Stage 53 — Enterprise Observability, Monitoring & SRE

Stage 53 adds an operations console at `/enterprise/observability/` (admin role
required), structured JSON request logs, OpenTelemetry server spans, Prometheus
request metrics, rolling service-level objectives, uptime probes, grouped
unhandled-error records, incident workflows, and auditable operator actions.

## Deploying the schema

The five Stage 53 tables are additive. Back up the database, deploy the new
application image, then run the migration once against the same database URL
used by the application:

```powershell
python upgrade_stage53.py
```

For a container deployment:

```powershell
docker exec <app-container> python upgrade_stage53.py
```

Set `APP_ENV=production`, a valid production `SECRET_KEY`, and the production
`DATABASE_URL` for the migration process. The script creates only the Stage 53
tables with `checkfirst`; it does not alter existing tables. Do not use
`db.create_all()` as a production schema migration.

## Integrations and configuration

- **Centralized logs:** request logs are JSON on stdout/stderr, with request,
  trace, span, route, status, and duration fields. Configure the container
  logging driver or a collector such as Fluent Bit, Vector, or OpenTelemetry
  Collector to ship them to the organization's log store. Request bodies,
  headers, query strings, and exception messages are not included in Stage 53
  records.
- **Distributed tracing:** incoming W3C `traceparent` context is continued and
  each request creates an OpenTelemetry server span. Set
  `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (or `OTEL_EXPORTER_OTLP_ENDPOINT`) to
  enable OTLP/HTTP export. Standard OpenTelemetry resource and exporter
  environment variables can be used for service name, headers, and environment.
- **Metrics and dashboards:** `GET /enterprise/observability/metrics` exposes
  Prometheus request counters and duration histograms. Set
  `OBSERVABILITY_METRICS_TOKEN` and scrape with
  `Authorization: Bearer <token>`; without a token, the route requires an
  administrator session. Restrict scrape network access as well. The protected
  `/api/overview` endpoint and admin page show service health, SLOs, incidents,
  uptime results, grouped errors, and operations audit events.
- **SLO/SLA alerts:** create objectives in the admin console or with
  `POST /enterprise/observability/api/slos`. Availability targets are decimal
  fractions (`0.999` means 99.9%); a latency target of `0` disables latency
  compliance tracking. When enough in-window requests exist, an availability
  or latency-compliance breach opens an incident; recovery resolves it.
- **Uptime checks:** configure a JSON array of trusted probes, for example:

  ```text
  UPTIME_CHECKS=[{"service":"public-web","url":"https://social.example.com/api/health/ready"}]
  ```

  Run `flask --app wsgi:app observability-check-uptime` from a scheduler (for
  example, once per minute) or use the admin dashboard's one-shot check action.
  A failed probe opens an incident; a successful probe resolves it. Probe URLs
  are deployment configuration, not user-controlled input. Configure
  `UPTIME_CHECK_TIMEOUT_SECONDS` from `0.1` to `30` as needed.
- **Incident management and audit:** administrators can open, acknowledge, and
  resolve incidents. SLO/uptime incident transitions, SLO changes, and
  error-group resolution are recorded in the existing `AuditLog` table.

## Operational boundaries

Request counters, latency histograms, and SLO windows are in-process rolling
data (the rolling sample buffer is bounded). They reset on process restart and
are not a cross-worker aggregation store. Scrape every application instance
directly and aggregate in Prometheus; for multi-worker deployments, use a
Prometheus multiprocess/OTel collector setup or a shared metrics backend before
treating these local SLO values as contractual SLA measurements.

The app records grouped error type, route, occurrence count, and correlation
IDs, but deliberately does not persist exception text or stack traces. OTLP
export is opt-in. Incident alerts are visible in the operations console; no
email, paging, chat, external error-tracking vendor, or Alertmanager receiver is
configured automatically. Connect the collector/alerting platform to the
Prometheus endpoint and route notifications through the organization's
approved integrations.

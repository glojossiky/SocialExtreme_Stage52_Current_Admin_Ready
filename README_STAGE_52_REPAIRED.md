# Social Extreme Stage 52 — Repaired Local Build

This package preserves the Stage 52 enterprise API gateway/service-discovery/event-bus foundation and fixes startup defects found during a source audit.

## Fast start on Windows

1. Extract the ZIP into a new folder.
2. Open that extracted folder in VS Code, or open the folder in File Explorer.
3. In VS Code Terminal, run:

   ```powershell
   python run.py
   ```

   Or double-click `RUN_SOCIAL_EXTREME.bat`.

On the first launch, `run.py` creates a project-local `venv`, installs the packages in `requirements.txt`, creates a local `.env` file with a generated development secret, creates the SQLite tables, and starts the web app. Internet access is needed on the first launch to install packages. Later launches reuse the environment; requirements are installed again only when `requirements.txt` changes.

When the server is ready, the local site opens automatically at `http://127.0.0.1:5000`. Keep the terminal open while using the site. Press `Ctrl+C` in that terminal to stop the server.

## Corrections included

- Initialised `db`, `login`, and `csrf` before importing the real-time module, avoiding the circular import that previously raised `cannot import name 'db'`.
- Renamed the `AnalyticsEvent.metadata` property to `metadata_dict`, because `metadata` is reserved by SQLAlchemy declarative models. This addresses the SQLAlchemy warning and the resulting `'property' object has no attribute 'tables'` startup failure.
- Registered Stage 52 gateway and observability blueprints inside `create_app()` instead of in module scope inside broad `try/except` blocks that silently skipped them.
- Removed duplicate production request/response-hook registration.
- Improved Stage 52 outbox table portability between SQLite and PostgreSQL, retry/lease handling, event IDs, dead-letter IDs, and relay transaction boundaries.
- Added authentication/administrator checks to sensitive gateway service-registry endpoints and validation for registered service URLs.
- Fixed missing legacy advertising templates and a broken live waiting-room endpoint reference discovered in route/template scanning.
- Added proper hidden CSRF fields to legacy POST forms and CSRF headers to browser-side live polling/studio requests, which previously could be rejected by CSRF protection.
- Fixed the Stage 50 database health check to use SQLAlchemy's `text()` function, corrected PostgreSQL URL normalization for the installed Psycopg 3 driver, and corrected admin-role checks to use the project's actual `role` field.
- Prevented disabled accounts from being restored by existing Flask-Login sessions and guarded the pending two-factor flow for disabled accounts.
- Made malformed live-poll option submissions return a client error instead of a server exception, and made terminal outbox relay failures write to the dead-letter table.
- Removed a duplicate `MobileDevice.push_token` field definition.
- Added a Windows-friendly auto-bootstrap launcher, generated local development secret, clearer startup errors, and automatic browser opening after the local server responds.

## Local-development scope and production cautions

The local launcher is for development only. It uses SQLite and the Flask-SocketIO development server. It does not start PostgreSQL, Redis, Celery workers, object storage/CDN, FFmpeg processing workers, or MediaMTX streaming services automatically. Those services require separate infrastructure and configuration. Payment, payout, app-store, push-notification, and live-streaming providers are not activated without their credentials and deployment-specific setup.

`db.create_all()` is used for local first-run setup. It is not a replacement for schema migrations on a database that already contains earlier-stage tables. Production deployment should use a reviewed Alembic migration plan and proper managed secrets, HTTPS, database backups, and service health checks.

## Useful local endpoints

- `/api/health/live` — process liveness
- `/api/health/ready` — database and optional Redis readiness
- `/gateway/health` — Stage 52 gateway health
- `/gateway/routes` — gateway route map
- `/enterprise/observability/trace` — request/trace/correlation IDs for the current request
- `/enterprise/observability/` — Stage 53 administrator operations dashboard
- `/enterprise/observability/metrics` — Stage 53 Prometheus request metrics

The gateway is an application-level control-plane foundation. It is not a replacement for a production ingress proxy/API gateway such as Nginx, Traefik, Kong, Envoy, or a managed cloud gateway.

See [README_STAGE_53.md](README_STAGE_53.md) for Stage 53 deployment, schema, and monitoring integration details.

See [README_STAGE_54.md](README_STAGE_54.md) for automated backend, browser, mobile, payment, load, and CI checks.

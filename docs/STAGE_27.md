# Stage 27 — Enterprise Security, Trust & Safety

Adds a defensive security layer for account sessions, privacy controls, content reporting, API credential management, moderation auditability, and privacy portability.

## Production requirements
- Put the application behind HTTPS and a managed WAF/CDN.
- Use Redis-backed distributed rate limiting instead of the local development limiter.
- Store secrets in a managed secret store; never commit `.env` files.
- Add malware scanning and content-type verification before making uploads public.
- Use a professional identity/KYC workflow where required for payments or regulated features.
- Establish retention/deletion schedules and obtain legal/privacy review before public launch.
- Use PostgreSQL migrations (Alembic/Flask-Migrate) for production schema changes.
- Require review/approval workflows for high-impact moderation actions.

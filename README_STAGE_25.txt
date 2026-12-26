SOCIAL EXTREME — STAGE 25
PRODUCTION INFRASTRUCTURE & DEVOPS FOUNDATION

Stage 25 turns the local-first application into a deployable architecture.
It adds PostgreSQL-ready configuration, Redis integration, Celery background
worker foundation, production Gunicorn entrypoint, Docker Compose services,
Nginx reverse proxy, health/readiness endpoints, metrics, request IDs,
security headers, database backup helper, CI compilation checks and an
object-storage configuration seam.

LOCAL WINDOWS
1. py -m venv venv
2. venv\Scripts\activate
3. pip install -r requirements.txt
4. py upgrade_db.py
5. py run.py

PRODUCTION COMPOSE
1. Copy .env.production.example to .env.production.
2. Set strong secrets and your real domain.
3. Set POSTGRES_PASSWORD in the shell/.env used by compose.
4. docker compose -f docker-compose.production.yml up -d --build
5. Verify /api/health/live and /api/health/ready.

IMPORTANT
- Use managed PostgreSQL/Redis in serious production when practical.
- Use object storage + CDN for user media; local disk is not a durable
  multi-server media solution.
- Use a dedicated streaming/ingest/CDN platform for live video/radio.
- Put HTTPS in front of Nginx and configure the real domain.
- Do not commit .env.production or credentials.
- Run provider-native PostgreSQL backups and test restoration regularly.
- Socket.IO can use Redis message_queue for multi-instance coordination;
  keep WEB_WORKERS conservative and test your hosting environment.
- Real-money payments and token redemption require appropriate legal,
  financial, tax, privacy and consumer-protection review before launch.

HEALTH
/api/health/live
/api/health/ready
/api/health/metrics

NEXT
Stage 26 should focus on media delivery/CDN, image/video/audio processing,
feed caching, database indexing and load/performance testing.

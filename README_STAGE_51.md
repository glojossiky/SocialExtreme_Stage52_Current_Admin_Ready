# Social Extreme Stage 51 — Enterprise Microservices & Service Architecture

Stage 51 introduces a gradual, production-oriented microservices architecture while preserving the existing Flask monolith. This is intentional: extracting everything at once would create unnecessary distributed-system risk.

## Service boundaries

Identity, Social, Messaging, Media, Live, Creator, Payments, Advertising, Marketplace, Events, Search, Notifications and Analytics are defined as independent service boundaries.

## Control plane

`app/microservices_stage51.py` exposes the service registry, mesh health and an HMAC-signed internal-service verification endpoint.

## Internal authentication

Service-to-service requests use a short-lived timestamp + request ID + HMAC-SHA256 signature. Set `SERVICE_MESH_SECRET` in production. This is an application-level trust layer, not a replacement for private networking, mTLS or a cloud service mesh.

## Events

`app/service_events_stage51.py` defines versioned event envelopes with event ID, aggregate, producer, correlation ID and causation ID. Celery/Redis can dispatch events through the existing worker infrastructure. For financial and critical workflows, the next hardening step is a database-backed transactional outbox.

## Migration strategy

1. Keep Flask as gateway/system of record.
2. Extract read-only workloads first.
3. Extract media/search/notifications next.
4. Extract messaging/live workloads.
5. Extract creator/advertising/marketplace.
6. Extract payments last and keep its ledger strongly isolated.
7. Give each service its own database/schema.
8. Replace synchronous cross-service writes with commands + events.
9. Add retries, idempotency, dead-letter queues and outbox/inbox processing.

## Important

The included service containers are **starter boundaries**, not claims that all existing domain code has already been migrated into 13 independent production services. The monolith remains functional and is the safe fallback while extraction proceeds.

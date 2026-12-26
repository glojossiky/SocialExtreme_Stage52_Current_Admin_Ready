# Stage 30 — Mobile API & Native-App Strategy

Stage 30 adds a versioned mobile API and native-client foundation while preserving the PWA.

## API

- `GET /api/v1/config`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/me`
- `GET /api/v1/feed`
- `GET /api/v1/notifications`
- `POST /api/v1/devices/register`

Access tokens are short-lived and stored only as SHA-256 hashes server-side. Refresh tokens rotate and old sessions are revoked.

## Native strategy

Android: Kotlin + Jetpack Compose.
iOS: Swift + SwiftUI.

Both use the same backend and domain services as web/PWA clients.

## Deep links

The project includes placeholder Android App Links and iOS Universal Links association files. Production deployment must replace them with the real package/bundle identifiers and domain rules.

## Mobile performance

The API uses cursor-style feed pagination and bounded response sizes. Native clients should use image variants/CDN URLs from Stage 26, background uploads, retry queues, and local caching without caching private data insecurely.

## Production requirements

Use HTTPS, managed secrets, PostgreSQL, Redis, rate limiting, monitoring, secure token storage, app attestation where appropriate, and a real push provider before public release.

# Stage 20 — Professional Broadcast Studio & Streaming Integration

Social Extreme now has a professional broadcast control layer on top of Stage 19.

## Features
- Pre-live waiting room
- Professional broadcast studio
- Stream-key generation and rotation with hashed storage
- Host/co-host/producer roles
- Guest invitations and acceptance/decline flow
- Live SXT gifts using the existing immutable-style token ledger
- Recording/replay archive foundation
- Provider-neutral streaming adapter contract
- Sandbox streaming provider
- Stream-health endpoint
- Production-ready separation between Flask control plane and media transport

## Production note
The sandbox adapter is intentionally non-production. A real provider adapter should provision ingest/playback endpoints, validate webhooks/status callbacks, protect provider credentials, issue signed playback URLs where supported, and connect to a CDN. Raw audio/video should not be transported through Flask itself.

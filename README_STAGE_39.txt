SOCIAL EXTREME — STAGE 39
PRODUCTION LIVE STREAMING INFRASTRUCTURE

Stage 39 separates raw media transport from the Flask application.

Added:
- RTMP and SRT ingest architecture
- MediaMTX dedicated live media origin
- HLS playback endpoint and Nginx reverse proxy
- Low-latency HLS configuration
- Stream provisioning control-plane API
- Signed/secret webhook boundary
- Live ingest session and stream metric database models
- Broadcast health API
- Recording job hook
- Docker Compose live-media service
- Provider-neutral design compatible with managed streaming providers

IMPORTANT:
- This package contains infrastructure/configuration, not a claim that a public
  global streaming CDN is already provisioned.
- Install/deploy MediaMTX and configure firewall/security before production use.
- For large audiences, use a dedicated live CDN/origin architecture.
- Never expose stream keys to clients or store raw keys in the database.

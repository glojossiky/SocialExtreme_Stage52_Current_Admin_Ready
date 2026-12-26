SOCIAL EXTREME — STAGE 36
Production Media Storage, CDN, Signing & Security-Scan Foundation

Built from Stage 35. This stage adds a provider-neutral server-side media delivery layer.

Added:
- Object-storage adapter abstraction with local development fallback.
- CDN URL abstraction using CDN_BASE_URL.
- Server-generated short-lived signed media URLs.
- Security-scan state model and queue endpoint.
- Media delivery metadata endpoint.
- Security status endpoint.
- Signed delivery refuses media that is still queued, failed, or flagged by a scanner.
- Existing Stage 26 media variants and Stage 35 resumable uploads are preserved.

Production integration still required:
- S3-compatible object storage or equivalent.
- CDN provider and private origin configuration.
- ClamAV or managed malware scanning.
- Background media workers for scanning/transcoding.
- Managed secrets and HTTPS.
- Lifecycle policies and backup/retention controls.

No cloud credentials are embedded in the mobile applications or source package.

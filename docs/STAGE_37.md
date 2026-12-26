# Social Extreme Stage 37

## Production cloud media + FCM/APNs + background workers

Stage 37 adds provider adapters without putting cloud or push credentials in Android/iOS apps.

### Cloud media
`app/cloud_media.py` provides local and S3-compatible storage adapters. Set `OBJECT_STORAGE_PROVIDER=s3` in production and supply the bucket/region/credentials through the deployment secret manager. `CDN_BASE_URL` can point at CloudFront, Cloudflare, or another CDN.

### Push
`app/push_providers.py` supports FCM HTTP v1 and APNs token authentication. Credentials are server-side only. Mobile clients register a provider/token at `/api/v1/push/register` using their existing bearer access token.

### Workers
`app/tasks_stage37.py` defines Celery contracts for cloud publication, push delivery and the media pipeline. Run a worker with the existing `worker.py` entry point and a production Redis broker.

### Important production controls
- Keep FCM service-account JSON and APNs private keys in a managed secret store.
- Rotate provider credentials.
- Treat push tokens as sensitive device identifiers; never expose them in API responses.
- Add provider response classification so invalid tokens are disabled rather than retried forever.
- Use PostgreSQL and Redis in production.
- Use object storage + CDN for user media; do not serve large media through Flask in production.
- Connect the media pipeline to malware scanning and FFmpeg workers before marking assets publishable.

# Social Extreme Stage 35

## Mobile Notifications, Background Sync & Resumable Media

Adds provider-neutral push payload routing, notification read synchronization, bounded reconnect sync, and resumable media upload APIs. Android and iOS receive native abstractions for background sync and resumable uploads.

### Production requirements
- Connect the provider-neutral push payloads to FCM and APNs from a server-side worker.
- Use HTTPS and object storage for resumable media in production.
- Add checksum validation, malware scanning, content moderation, and multipart/object-storage uploads before public release.
- Never store access/refresh tokens in background job payloads or push notifications.

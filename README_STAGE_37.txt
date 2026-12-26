Social Extreme Stage 37
Production cloud media + FCM/APNs + background workers.

New mobile endpoints:
POST /api/v1/push/register
GET  /api/v1/notifications/center

Server-side adapters:
app/cloud_media.py
app/push_providers.py
app/tasks_stage37.py

Do not place FCM, APNs, S3/R2, CDN or private signing credentials in mobile source code.
See docs/STAGE_37.md and .env.stage37.example.

# Social Extreme Stage 34 — Native Media, Background Work & Push Runtime

## Added
- Authenticated mobile media upload API: `POST /api/v1/media/upload`.
- Media metadata/processing status API: `GET /api/v1/media/<id>`.
- Android Media3 playback abstraction for podcast, radio and live playback.
- Android WorkManager queue hook for background media uploads.
- iOS AVPlayer playback abstraction.
- iOS background URLSession upload service.
- Provider-neutral push/background architecture remains compatible with Stage 33.

## Security
- Uploads require the existing short-lived bearer access token.
- Refresh tokens are never placed in media tasks or playback state.
- Upload size and MIME checks are enforced server-side.
- Production should add malware scanning, transcoding, object storage, signed CDN URLs and resumable/multipart upload.

## Validation boundary
Backend Python is compile-validated. Native Android/iOS source and configuration are structurally validated; full Gradle/Xcode builds require their platform toolchains.

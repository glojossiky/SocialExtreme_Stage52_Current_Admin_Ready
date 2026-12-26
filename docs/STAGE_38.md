# Social Extreme — Stage 38

## Production Media Processing Pipeline

Stage 38 turns the Stage 37 media-processing contract into an executable worker pipeline.

### Pipeline
1. Security/integrity gate (optional ClamAV when `CLAMSCAN_BIN`/`clamscan` is available).
2. SHA-256 integrity hash and FFprobe metadata extraction.
3. Image variants through the existing Pillow pipeline.
4. Audio normalization to AAC/M4A at 128 kbps.
5. Video H.264/AAC renditions at 360p, 720p and 1080p.
6. HLS VOD preparation with a master playlist and 720p segments.
7. Publish outputs through the existing local or S3-compatible object-storage adapter.
8. Record every published output in `MediaVariant` and update `MediaProcessingJob`.

### Worker
Run Redis plus Celery in production:

```text
celery -A worker.celery worker --loglevel=INFO
```

FFmpeg and FFprobe must be installed on the worker image/host. They are intentionally **not** bundled into Python dependencies.

### Environment
- `OBJECT_STORAGE_PROVIDER=local|s3|r2|spaces`
- `OBJECT_STORAGE_BUCKET=...`
- `OBJECT_STORAGE_REGION=...`
- `OBJECT_STORAGE_ENDPOINT=...` (optional)
- `CDN_BASE_URL=...` (optional)
- `MEDIA_ENABLE_HLS=true|false`
- `FFMPEG_BIN=...` (optional path)
- `FFPROBE_BIN=...` (optional path)
- `CLAMSCAN_BIN=...` (optional path)

### API
- `POST /media-processing/api/<asset_id>/queue`
- `GET /media-processing/api/<asset_id>`

The queue endpoint is authenticated and owner-only. The status endpoint reports processing jobs and published variants.

### Important production boundary
This stage prepares and publishes VOD media. It does not replace a dedicated live streaming platform, DRM system, enterprise transcoding service, or a production malware-scanning provider. Those remain separate infrastructure decisions.

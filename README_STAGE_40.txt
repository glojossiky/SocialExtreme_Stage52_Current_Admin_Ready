SOCIAL EXTREME — STAGE 40
Advanced Live Streaming & Radio Production

Adds:
- adaptive live rendition profile control (360p/480p/720p/1080p)
- live manifest/profile API
- configurable DVR/time-shift window
- recording/replay workflow
- stream telemetry endpoint
- broadcaster live controls
- radio HLS endpoint provisioning
- radio stream metrics
- FFmpeg-aware Celery live worker queue
- production Docker image with FFmpeg installed

Important:
Flask remains the control plane. MediaMTX remains the ingest origin. FFmpeg is a
worker-side tool and should be supervised in production. Large-scale delivery
still requires CDN/origin scaling and a proper live transcoding fleet.

Key routes:
POST /live-advanced/api/<broadcast_id>/prepare
POST /live-advanced/api/<broadcast_id>/control
GET  /live-advanced/api/<broadcast_id>/manifest
POST /live-advanced/api/<broadcast_id>/dvr
POST /live-advanced/api/<broadcast_id>/record
POST /live-advanced/api/<broadcast_id>/replay
GET  /live-advanced/api/<broadcast_id>/telemetry
POST /live-advanced/api/radio/<station_id>/prepare
POST /live-advanced/api/radio/<station_id>/metric

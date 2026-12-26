# Stage 40 — Advanced Live Streaming & Radio Production

## Architecture

OBS/Streamlabs/mobile encoder → RTMP/SRT → MediaMTX origin → HLS → CDN/viewers.
Flask controls users, permissions, broadcast metadata, moderation and stream state.
Celery/FFmpeg handles worker-side packaging/recording plans.

## Adaptive profiles

The control plane exposes 360p, 480p, 720p and 1080p profiles. A production
transcoding fleet should generate each rendition and a master HLS manifest. Do not
run one FFmpeg process per viewer.

## DVR/time shift

The API records a desired rolling window and segment duration. The actual rolling
buffer is provided by the HLS origin/packager; retain enough segments on the origin
and place CDN caching in front for scale.

## Recording/replay

Recording requests create an auditable BroadcastRecording. A Celery worker produces
the FFmpeg command plan. Production should execute it in a supervised worker and
publish the finished MP4/HLS assets to object storage/CDN.

## Radio

Radio stations receive an HLS endpoint using the same media origin. Audio should be
encoded at a suitable bitrate (for example 96–192 kbps AAC) and distributed through
the CDN. Long-running radio should use a dedicated audio ingest/packaging process.

## Production safeguards

- Never expose stream keys.
- Keep FFmpeg processes supervised and resource-limited.
- Use separate live workers from ordinary web workers at scale.
- Store recordings in object storage, not ephemeral containers.
- Put HLS behind a CDN for large audiences.
- Monitor CPU, memory, bitrate, dropped frames, encoder latency and viewer counts.
- Do not claim live transcoding is active until FFmpeg workers and the media origin
  have been deployed and tested end-to-end.

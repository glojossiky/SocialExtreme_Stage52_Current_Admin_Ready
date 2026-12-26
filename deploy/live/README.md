# Stage 39 — Live streaming infrastructure

Social Extreme's Flask application remains the control plane. Raw media is handled by a dedicated **MediaMTX** service.

## Transport

- RTMP ingest: `rtmp://LIVE_INGEST_HOST:1935/sxt-<broadcast_id>`
- SRT ingest: `srt://LIVE_INGEST_HOST:8890?streamid=sxt-<broadcast_id>`
- HLS playback: `https://LIVE_HLS_HOST/hls/sxt-<broadcast_id>/index.m3u8` (reverse-proxy the MediaMTX HLS port)

The stream key remains a secret. Never put it in public pages, logs, analytics events, or mobile push payloads.

## Environment

Set:

- `LIVE_INGEST_RTMP_BASE=rtmp://live.example.com:1935`
- `LIVE_INGEST_SRT_BASE=srt://live.example.com:8890?streamid=` (provider-specific clients may append the path)
- `LIVE_HLS_BASE_URL=https://live.example.com/hls`
- `LIVE_WEBHOOK_SECRET=<long-random-secret>`
- `LIVE_HLS_LOW_LATENCY=true`

## Production topology

Internet → firewall → MediaMTX → HLS/CDN → viewers.
Flask/Gunicorn handles accounts, authorization, chat, moderation and metadata; it does not carry raw video bytes.

For large audiences, place a managed live-video/CDN layer in front of HLS and use a multi-node media origin architecture. MediaMTX is the self-hosted origin/control component, not a global CDN.

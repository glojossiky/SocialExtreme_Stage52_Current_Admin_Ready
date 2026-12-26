# Stage 26 — Global Media Delivery & Performance Engineering

Media path: original upload -> object storage -> background processing -> optimized variants -> CDN -> client.

Images get thumb/small/medium/large WebP variants. Video/audio create processing jobs for a worker/FFmpeg or managed media service. Public variants use long cache lifetimes; private originals remain protected.

Set `CDN_BASE_URL` to use a CDN. For production, move originals/variants to object storage and make the CDN the public media origin. Do not transcode in web requests. Use HLS/DASH for long video and adaptive audio for podcasts/radio.

Mobile rules: responsive images, lazy loading, pagination, compressed media, range requests, adaptive streaming, and no public caching of private data.

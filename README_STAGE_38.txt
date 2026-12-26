SOCIAL EXTREME — STAGE 38
Production Media Processing & Transcoding

This package starts from verified Stage 37 and adds an executable Celery media pipeline.

Windows local setup remains:
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

For media processing, install FFmpeg and FFprobe on the worker machine and make them available on PATH, or set FFMPEG_BIN and FFPROBE_BIN.

The web application can queue processing through:
  POST /media-processing/api/<asset_id>/queue
and inspect:
  GET /media-processing/api/<asset_id>

Do not put cloud credentials, FCM/APNs keys, or storage secrets in the mobile applications.

# Social Extreme — Stage 4

Stage 4 adds the real local media upload foundation and 24-hour Stories.

Run:
  py -m venv venv
  venv\\Scripts\\activate
  pip install -r requirements.txt
  py run.py

Open http://127.0.0.1:5000

Use Media Studio after logging in to upload images, videos or audio/podcast files.

Limits:
- Images: 15 MB
- Audio: 50 MB
- Video: 100 MB

Stories expire after 24 hours.

Production warning: this is still a development/local storage implementation. Production media should use private object storage, signed URLs/CDN delivery, malware scanning, transcoding and moderation.

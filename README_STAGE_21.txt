SOCIAL EXTREME — STAGE 21
Mobile/PWA + Advanced Real-Time Experience

What was added:
- Installable Progressive Web App manifest and service worker.
- Offline app shell with a dedicated offline page.
- Mobile-first bottom navigation and touch-friendly creator controls.
- Mobile Media Studio using browser MediaRecorder for audio/video.
- Private mobile recording upload into the existing MediaAsset library.
- Camera/microphone live preflight screen.
- Media Session API controls for supported audio browsers/devices.
- Push subscription storage and notification preference controls.
- Real-time notification events over Socket.IO with private user rooms.
- Stage 21 mobile dashboard.

Windows setup:
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

Open:
  http://127.0.0.1:5000/mobile/
  http://127.0.0.1:5000/mobile/record
  http://127.0.0.1:5000/mobile/live-preflight
  http://127.0.0.1:5000/mobile/push

PWA notes:
- localhost is suitable for development; production PWA/push should use HTTPS.
- Browser push subscription is stored, but actual server-to-browser push delivery requires VAPID keys and a push delivery implementation/provider.
- Do not put VAPID private keys in client-side JavaScript.
- The service worker deliberately does NOT cache private account pages, API responses, media files, or authenticated content.

Streaming notes:
- Camera/microphone preflight is browser-side only.
- Large-scale live video/radio transport remains the responsibility of the Stage 20 streaming provider/CDN architecture, not Flask.

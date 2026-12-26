SOCIAL EXTREME — STAGE 10
==========================
Real-Time Messaging

Features:
- Flask-SocketIO real-time transport
- Live message delivery using the existing Message model
- Typing indicators
- Online/offline presence (single-process development foundation)
- Read receipts
- Real-time notifications and analytics
- Server-side conversation membership checks
- Existing HTTP messaging remains available as fallback

Run:
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  py run.py

Production:
- Use Redis as a Socket.IO message queue for multiple workers.
- Move presence into shared storage.
- Restrict CORS to trusted web/mobile origins.
- Use a reverse proxy that supports WebSockets.

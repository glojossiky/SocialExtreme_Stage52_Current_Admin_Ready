SOCIAL EXTREME — STAGE 20
Professional Broadcast Studio & Streaming Integration

Windows:
  py -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

Broadcast Studio:
  http://127.0.0.1:5000/live/

Professional Studio for a broadcast:
  http://127.0.0.1:5000/broadcast/<broadcast_id>/studio

Waiting Room:
  http://127.0.0.1:5000/broadcast/<broadcast_id>/waiting-room

Stage 20 does not carry raw large-scale video/audio through Flask. Use a dedicated streaming provider/CDN for production media transport.

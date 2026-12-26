SOCIAL EXTREME — STAGE 41

Professional Live Studio and Viewer Experience

Adds:
- Professional broadcaster dashboard at /live-studio/<broadcast_id>
- Camera/microphone/network/stream-key/playback preflight checks
- Studio preferences and quality selector
- Low-latency, chat and reactions controls
- Stream telemetry dashboard
- DVR window controls
- Chat mute/unmute moderation API
- Producer/guest visibility
- Replay visibility
- Live player preview and quality controls

Windows local run:
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Open /live/ for Live Studio. For a specific broadcast, /live-studio/<broadcast_id> opens the professional studio.

Important: browser preflight verifies user-provided/browser-side readiness signals; it does not replace real network diagnostics. Actual camera capture/streaming still uses the configured ingest provider/MediaMTX/OBS or mobile broadcaster.

SOCIAL EXTREME — STAGE 26
Global Media Delivery, CDN & Performance Engineering

Local: py -m venv venv; venv\Scripts\activate; pip install -r requirements.txt; py upgrade_db.py; py run.py

Endpoints: /media-delivery/api/<asset_id>, /media-delivery/optimize/<asset_id>, /media-delivery/variant/<asset_id>/<variant>.

Production: connect object storage + CDN and a background media service/FFmpeg pipeline. Flask should not carry large-scale live media traffic.

SOCIAL EXTREME — STAGE 16
Advanced Communities & Organisational Hub

Adds community feeds, announcements, moderator roles, organisation feeds, announcements, staff/admin roles, invitations, verification-request foundation, and audit logging.

Windows:
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Community spaces: /community-space/<community_id>
Organisation spaces: /hub-space/<slug>

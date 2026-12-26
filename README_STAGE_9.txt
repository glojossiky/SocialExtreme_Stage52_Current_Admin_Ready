SOCIAL EXTREME — STAGE 9
========================
Unified Search + Notification Center

New features:
- Unified search across People, Posts, Communities, Organisational Hubs, Exchange Zone listings, and Happening events.
- Search analytics event logging.
- Dedicated notification center.
- Unread notification count in navigation.
- Mark one notification as read.
- Mark all notifications as read.
- Notification presentation grouped by source/action type.
- Existing Stage 8 features preserved.

Run:
  py -m venv venv
  venv\\Scripts\\activate
  pip install -r requirements.txt
  py run.py

Existing SQLite databases do not need new columns for Stage 9; the feature uses existing Notification and domain tables. For production, use migrations (Alembic/Flask-Migrate) instead of db.create_all().

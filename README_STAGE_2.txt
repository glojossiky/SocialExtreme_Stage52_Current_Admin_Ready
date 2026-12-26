SOCIAL EXTREME — STAGE 2

This stage adds the social graph and engagement layer:
- profiles
- follow/unfollow
- personalized feed
- likes
- comments
- user/post search
- image/video/audio URL post foundation
- mobile-friendly layout

INSTALL (Windows)
1. Extract this ZIP.
2. Open Command Prompt in the extracted folder.
3. Create a virtual environment:
   py -m venv venv
4. Activate it:
   venv\Scripts\activate
5. Install packages:
   pip install -r requirements.txt
6. Copy .env.example to .env and change SECRET_KEY.
7. If you already used the Stage 1 SQLite database, run:
   py upgrade_db.py
8. Start:
   py run.py
9. Open http://127.0.0.1:5000

If this is a fresh installation, no database upgrade command is required.

NOTE: This stage uses media URLs as a temporary foundation. Stage 3 will add real uploads, file validation, object storage/CDN delivery, Stories and media processing.

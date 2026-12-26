SOCIAL EXTREME — STAGE 17
Advanced Content System

Added: hashtags, mentions, bookmarks, reposts, content reporting, privacy option (public/followers/only me), reels/podcast media types, post media/gallery model foundation, content controls and hashtag discovery.

Run:
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Pages:
/ — feed and advanced composer
/bookmarks — saved posts
/hashtag/<name> — hashtag discovery

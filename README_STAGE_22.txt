SOCIAL EXTREME — STAGE 22
Advanced Feed Intelligence, Content Discovery & Recommendation Engine

Added:
- Unified Discover feed across posts, podcasts, radio, live video/radio, communities, Organisational Hubs, Exchange Zone and Happening.
- Personalized scoring using freshness, relationship, engagement, follows and topic signals.
- Lightweight user preference profile that learns from discovery interactions.
- Impression, view, save, share, complete and skip/feedback event tracking.
- Topic affinity from hashtags and content interactions.
- Diversity controls so one content type does not dominate the first screen.
- Discovery API: GET /discover/api
- Discovery event API: POST /discover/event
- Feedback API: POST /discover/feedback
- Trending topics API foundation: GET /discover/topics
- Responsive Discover UI.
- Recommendation impressions and analytics for future ML/offline ranking.

This is a production-oriented ranking foundation, not a claim of machine-learning accuracy. It intentionally starts with transparent heuristic scoring so the system can be measured before introducing heavier ML infrastructure.

Run on Windows:
cd SocialExtreme_Stage22
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Open:
http://127.0.0.1:5000/discover/

Production next steps:
- Redis/queue for feature aggregation.
- PostgreSQL indexes and materialized feeds.
- Offline ranking jobs and feature store.
- Embeddings/vector search for semantic recommendations.
- A/B testing and recommendation safety controls.
- Per-content privacy and moderation filters before ranking.

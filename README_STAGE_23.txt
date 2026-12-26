SOCIAL EXTREME — STAGE 23
Advanced Search, Autocomplete & Trending Engine

Added:
- Unified search across people, posts, hashtags, podcasts, radio, live broadcasts, communities, Organisational Hubs, Exchange Zone and Happening.
- SearchQuery and SearchClick analytics models.
- Search autocomplete API at /search/suggestions.
- Search click tracking at /search/click.
- TrendingEntity model and live trend calculation.
- Trending page at /trending/ and API at /trending/api.
- Trending signals include hashtag velocity, live viewers, new media, upcoming events and recently created discovery objects.
- Mobile-responsive search/trending UI.

Windows:
cd SocialExtreme_Stage25
py -m venv venv
venv\\Scripts\\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Open:
http://127.0.0.1:5000/search?q=...
http://127.0.0.1:5000/trending/

Production note: trend calculation is intentionally transparent and database-backed. At larger scale, move ranking/trend aggregation to Redis/Celery/background workers and add a dedicated search engine such as OpenSearch/Elasticsearch.

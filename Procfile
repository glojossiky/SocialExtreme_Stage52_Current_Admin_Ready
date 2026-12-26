web: gunicorn --worker-class gthread --threads 100 --workers 1 wsgi:app
worker: celery -A worker.celery worker --loglevel=INFO

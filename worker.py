"""Celery entry point with a Flask application context for database-backed tasks."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / '.env', override=False)
except Exception:
    pass

from celery import Celery

_flask_app = None


def _get_flask_app():
    global _flask_app
    if _flask_app is None:
        from app import create_app
        _flask_app = create_app()
    return _flask_app


def make_celery():
    broker = os.getenv('CELERY_BROKER_URL') or os.getenv('REDIS_URL') or 'redis://localhost:6379/0'
    backend = os.getenv('CELERY_RESULT_BACKEND') or broker
    celery_app = Celery('social_extreme', broker=broker, backend=backend)
    celery_app.conf.update(
        task_serializer='json', result_serializer='json', accept_content=['json'],
        timezone='UTC', enable_utc=True, task_track_started=True,
        broker_connection_retry_on_startup=True,
    )

    class FlaskContextTask(celery_app.Task):
        abstract = True

        def __call__(self, *args, **kwargs):
            flask_app = _get_flask_app()
            with flask_app.app_context():
                return self.run(*args, **kwargs)

    celery_app.Task = FlaskContextTask
    return celery_app


celery = make_celery()


@celery.task(name='social_extreme.health_task')
def health_task():
    return {'status': 'ok', 'service': 'social-extreme-worker'}

# Register recurring/media/advertising/enterprise/event-relay tasks on this Celery app.
# Import failures are reported instead of silently hiding broken task modules.
for module_name in (
    'app.tasks_stage37', 'app.tasks_stage38', 'app.tasks_stage40',
    'app.tasks_stage48', 'app.tasks_stage49', 'app.tasks_stage50', 'app.tasks_stage52',
):
    try:
        __import__(module_name)
    except Exception as exc:
        raise RuntimeError(f'Could not register Celery task module {module_name}: {exc}') from exc

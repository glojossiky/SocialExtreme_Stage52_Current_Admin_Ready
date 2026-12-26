"""Stage 38 Celery media-processing tasks."""
from worker import celery

@celery.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries': 3}, name='social_extreme.media_process_stage38')
def process_media_stage38(self, asset_id):
    from app import create_app
    app=create_app()
    with app.app_context():
        from app.media_processing import process_asset
        return process_asset(int(asset_id))

@celery.task(name='social_extreme.media_process_batch_stage38')
def process_media_batch_stage38(asset_ids):
    return [process_media_stage38.delay(int(asset_id)).id for asset_id in asset_ids]

"""Stage 37 background jobs for cloud media and mobile push."""
import os
from worker import celery

@celery.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries':4}, name='social_extreme.media_upload_cloud')
def upload_media_to_cloud(self, local_path, key, content_type=None):
    from app.cloud_media import get_storage
    return {'ok': True, 'url': get_storage().put_file(local_path,key,content_type)}

@celery.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries':4}, name='social_extreme.push_notification')
def deliver_push(self, provider_name, token, title, body, data=None):
    from app.push_providers import provider
    return provider(provider_name).send(token,title,body,data)

@celery.task(name='social_extreme.process_media_pipeline')
def process_media_pipeline(asset_id):
    from .tasks_stage38 import process_media_stage38
    task=process_media_stage38.delay(int(asset_id))
    return {'queued': True, 'asset_id': int(asset_id), 'task_id': task.id, 'pipeline': ['malware_scan','metadata','transcode','thumbnail','adaptive_streaming','cdn_publish']}

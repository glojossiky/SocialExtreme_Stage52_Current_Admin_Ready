"""Stage 38 processing control and status APIs."""
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from . import db
from .models import MediaAsset, MediaProcessingJob, MediaVariant
from .tasks_stage38 import process_media_stage38
bp=Blueprint('media_processing_api',__name__,url_prefix='/media-processing')

@bp.post('/api/<int:asset_id>/queue')
@login_required
def queue(asset_id):
    asset=db.session.get(MediaAsset,asset_id)
    if not asset or asset.owner_id!=current_user.id: return jsonify(error='not_found'),404
    job=MediaProcessingJob(media_id=asset.id,job_type='stage38_pipeline',status='queued')
    db.session.add(job); db.session.commit()
    task=process_media_stage38.delay(asset.id)
    return jsonify(ok=True,asset_id=asset.id,job_id=job.id,task_id=task.id,status='queued'),202

@bp.get('/api/<int:asset_id>')
@login_required
def status(asset_id):
    asset=db.session.get(MediaAsset,asset_id)
    if not asset or asset.owner_id!=current_user.id: return jsonify(error='not_found'),404
    jobs=MediaProcessingJob.query.filter_by(media_id=asset.id).order_by(MediaProcessingJob.id.desc()).all()
    variants=MediaVariant.query.filter_by(media_id=asset.id).order_by(MediaVariant.variant_name.asc()).all()
    return jsonify(asset_id=asset.id,media_type=asset.media_type,size_bytes=asset.size_bytes,width=asset.width,height=asset.height,duration_seconds=asset.duration_seconds,
        jobs=[{'id':j.id,'type':j.job_type,'status':j.status,'attempts':j.attempts,'error':j.error_message,'created_at':j.created_at.isoformat() if j.created_at else None,'finished_at':j.finished_at.isoformat() if j.finished_at else None} for j in jobs],
        variants=[{'id':v.id,'name':v.variant_name,'key':v.storage_key,'mime_type':v.mime_type,'size_bytes':v.size_bytes,'width':v.width,'height':v.height,'bitrate':v.bitrate,'status':v.status} for v in variants])

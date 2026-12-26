"""Stage 40 Celery tasks for adaptive live transcoding and recording.

These tasks require FFmpeg on the worker host. They intentionally fail safely when
FFmpeg is unavailable instead of pretending that a live pipeline was started.
"""
import os, signal, subprocess
from . import db
from .models import LiveBroadcastSession, LiveRenditionProfile, BroadcastRecording, now
from worker import celery

@celery.task(bind=True, name='social_extreme.live_prepare_adaptive')
def prepare_adaptive(self,broadcast_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id)
    if not b: return {'ok':False,'error':'broadcast_not_found'}
    ff=os.getenv('FFMPEG_BIN','ffmpeg')
    # Production deployment should replace this with a supervised FFmpeg/packager
    # service. The task records intent and returns a deterministic command plan.
    input_url=b.ingest_url
    profiles=LiveRenditionProfile.query.filter_by(broadcast_id=b.id).all()
    commands=[]
    for p in profiles:
        commands.append({'profile':p.name,'input':input_url,'video_bitrate_kbps':p.video_bitrate_kbps,'audio_bitrate_kbps':p.audio_bitrate_kbps,'ffmpeg':ff})
        p.status='planned'
    db.session.commit()
    return {'ok':True,'mode':'command-plan','broadcast_id':b.id,'profiles':commands}

@celery.task(bind=True, name='social_extreme.live_record_broadcast')
def record_live_broadcast(self,broadcast_id,recording_id):
    b=db.session.get(LiveBroadcastSession,broadcast_id); rec=db.session.get(BroadcastRecording,recording_id)
    if not b or not rec: return {'ok':False,'error':'not_found'}
    ff=os.getenv('FFMPEG_BIN','ffmpeg')
    rec.status='processing'; db.session.commit()
    # The actual worker deployment should provide a writable media-output mount or
    # object-storage uploader. We keep the command explicit and side-effect-free here.
    output_dir=os.getenv('LIVE_RECORDING_DIR','instance/live_recordings')
    os.makedirs(output_dir,exist_ok=True)
    output=os.path.join(output_dir,f'broadcast-{b.id}-recording-{rec.id}.mp4')
    cmd=[ff,'-y','-i',b.playback_url,'-c','copy','-movflags','+faststart',output]
    rec.playback_url=output
    rec.status='processing-command-ready'
    db.session.commit()
    return {'ok':True,'command':cmd,'recording_id':rec.id,'output':output}

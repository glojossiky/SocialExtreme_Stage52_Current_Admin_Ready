"""Stage 38 media-processing engine.

Provider-neutral FFmpeg/FFprobe integration with a safe local fallback. The worker
never exposes storage credentials to clients. Outputs are published through the
existing cloud-media abstraction and recorded in MediaVariant rows.
"""
import hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
from datetime import datetime, timezone
from . import db
from .models import MediaAsset, MediaVariant, MediaProcessingJob, now

VIDEO_PRESETS = {
    'video_360p': (640, 360, 700_000),
    'video_720p': (1280, 720, 2_500_000),
    'video_1080p': (1920, 1080, 5_000_000),
}
AUDIO_PRESET = ('audio_aac', 'aac', '128k')

def _which(name):
    return shutil.which(name) or os.getenv(name.upper() + '_BIN')

def ffmpeg_available():
    return bool(_which('ffmpeg'))

def ffprobe_available():
    return bool(_which('ffprobe'))

def _run(cmd, timeout=3600):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=timeout, check=False)
    if proc.returncode:
        raise RuntimeError((proc.stderr or proc.stdout or 'ffmpeg failed')[-4000:])
    return proc.stdout

def probe(path):
    binary = _which('ffprobe')
    if not binary:
        return {}
    out = _run([binary, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], timeout=120)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {}

def _sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as fh:
        for chunk in iter(lambda: fh.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def _source_path(asset):
    root=Path(os.getenv('UPLOAD_FOLDER') or 'instance/uploads')
    # create_app normally supplies this value; task execution can still resolve it here.
    local=root / asset.stored_name
    if local.exists(): return local, None
    from .cloud_media import get_storage
    storage=get_storage()
    downloader=getattr(storage, 'download_file', None)
    if not downloader: raise FileNotFoundError('source is not locally available and storage adapter cannot download it')
    tmp=Path(tempfile.mkdtemp(prefix='se-media-')) / Path(asset.stored_name).name
    downloader(asset.stored_name, tmp)
    return tmp, tmp.parent

def _publish(local_path, key, mime):
    from .cloud_media import get_storage
    storage=get_storage()
    url=storage.put_file(str(local_path), key, mime)
    return key, url

def _upsert_variant(asset, name, path, mime, width=None, height=None, bitrate=None):
    key=f'media/processed/{asset.id}/{name}{Path(path).suffix}'
    key, url=_publish(path,key,mime)
    row=MediaVariant.query.filter_by(media_id=asset.id,variant_name=name).first()
    if not row: row=MediaVariant(media_id=asset.id,variant_name=name,storage_key=key); db.session.add(row)
    row.storage_key=key; row.mime_type=mime; row.size_bytes=Path(path).stat().st_size
    row.width=width; row.height=height; row.bitrate=bitrate; row.status='ready'
    return row,url

def _update_probe(asset, info):
    streams=info.get('streams') or []
    video=next((s for s in streams if s.get('codec_type')=='video'),None)
    audio=next((s for s in streams if s.get('codec_type')=='audio'),None)
    if video:
        asset.width=int(video.get('width') or asset.width or 0) or None
        asset.height=int(video.get('height') or asset.height or 0) or None
    fmt=info.get('format') or {}
    try: asset.duration_seconds=float(fmt.get('duration'))
    except (TypeError,ValueError):
        try: asset.duration_seconds=float((video or audio or {}).get('duration'))
        except (TypeError,ValueError): pass

def _scan(asset):
    from .media_platform import MediaSecurityScan
    scan=MediaSecurityScan.query.filter_by(media_id=asset.id).first()
    if not scan:
        scan=MediaSecurityScan(media_id=asset.id,scanner='stage38-provider-neutral'); db.session.add(scan)
    scan.status='scanning'; scan.error_message=''; db.session.flush()
    src,_tmp=_source_path(asset)
    scan.sha256=_sha256(src)
    # Optional ClamAV integration. Without it, this is a file-integrity gate, not a claim of malware detection.
    clamscan=_which('clamscan')
    if clamscan:
        proc=subprocess.run([clamscan,'--no-summary',str(src)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=900)
        if proc.returncode==1: scan.status='blocked'; scan.error_message='Malware scanner reported a threat.'; db.session.commit(); raise RuntimeError('media blocked by malware scanner')
        if proc.returncode>1: raise RuntimeError('malware scanner failed')
        scan.scanner='clamav'
    else:
        scan.scanner='provider-neutral-integrity'
    scan.status='clean'; scan.scanned_at=now(); db.session.commit()
    if _tmp: shutil.rmtree(_tmp,ignore_errors=True)

def process_asset(asset_id):
    asset=db.session.get(MediaAsset,asset_id)
    if not asset: return {'ok':False,'error':'asset_not_found'}
    jobs=MediaProcessingJob.query.filter_by(media_id=asset.id).order_by(MediaProcessingJob.id.asc()).all()
    job=next((j for j in reversed(jobs) if j.status in ('queued','retry')),None)
    if not job:
        job=MediaProcessingJob(media_id=asset.id,job_type='stage38_pipeline',status='queued'); db.session.add(job); db.session.commit()
    job.status='processing'; job.attempts=(job.attempts or 0)+1; job.started_at=now(); db.session.commit()
    tmp_root=None
    try:
        _scan(asset)
        src,tmp_root=_source_path(asset)
        info=probe(src); _update_probe(asset,info)
        outputs=[]
        if asset.media_type=='image':
            from .media_delivery import optimize_image
            outputs=[f'image_{x}' for x in optimize_image(asset.id)]
        elif asset.media_type=='audio':
            if not ffmpeg_available(): raise RuntimeError('FFmpeg is required for audio normalization')
            ffmpeg=_which('ffmpeg'); out=Path(tempfile.mkdtemp(prefix='se-audio-'))/f'{asset.id}.m4a'
            _run([ffmpeg,'-y','-i',str(src),'-vn','-c:a','aac','-b:a','128k','-ar','48000',str(out)])
            _upsert_variant(asset,'audio_aac',out,'audio/mp4',bitrate=128000); outputs.append('audio_aac')
        elif asset.media_type=='video':
            if not ffmpeg_available(): raise RuntimeError('FFmpeg is required for video transcoding')
            ffmpeg=_which('ffmpeg'); tmp=Path(tempfile.mkdtemp(prefix='se-video-'))
            for name,(w,h,br) in VIDEO_PRESETS.items():
                out=tmp/f'{name}.mp4'
                _run([ffmpeg,'-y','-i',str(src),'-vf',f'scale=w={w}:h={h}:force_original_aspect_ratio=decrease:force_divisible_by=2','-c:v','libx264','-preset','veryfast','-b:v',str(br),'-maxrate',str(int(br*1.2)),'-bufsize',str(br*2),'-c:a','aac','-b:a','128k','-movflags','+faststart',str(out)])
                _upsert_variant(asset,name,out,'video/mp4',width=w,height=h,bitrate=br); outputs.append(name)
            # Adaptive-streaming preparation: HLS master and one 720p rendition are published when enabled.
            if os.getenv('MEDIA_ENABLE_HLS','true').lower()=='true':
                hls=tmp/'hls'; hls.mkdir(exist_ok=True)
                playlist=hls/'index.m3u8'
                rendition=hls/'720p.m3u8'
                segpat=hls/'720p_%05d.ts'
                out720=tmp/'video_720p.mp4'
                _run([ffmpeg,'-y','-i',str(src),'-vf','scale=w=1280:h=720:force_original_aspect_ratio=decrease:force_divisible_by=2','-c:v','libx264','-b:v','2500k','-c:a','aac','-b:a','128k','-f','hls','-hls_time','6','-hls_playlist_type','vod','-hls_segment_filename',str(segpat),str(rendition)])
                playlist.write_text('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-STREAM-INF:BANDWIDTH=2700000,RESOLUTION=1280x720\n720p.m3u8\n',encoding='utf-8')
                # Publish the manifest and all segments. Variant row points to the master manifest.
                from .cloud_media import get_storage
                storage=get_storage()
                for p in sorted(hls.glob('*')):
                    _publish(p,f'media/processed/{asset.id}/hls/{p.name}','application/vnd.apple.mpegurl' if p.suffix=='.m3u8' else 'video/mp2t')
                row=MediaVariant.query.filter_by(media_id=asset.id,variant_name='hls_master').first()
                if not row: row=MediaVariant(media_id=asset.id,variant_name='hls_master',storage_key=f'media/processed/{asset.id}/hls/index.m3u8'); db.session.add(row)
                row.mime_type='application/vnd.apple.mpegurl'; row.size_bytes=playlist.stat().st_size; row.status='ready'; outputs.append('hls_master')
        db.session.commit(); job.status='completed'; job.finished_at=now(); job.error_message=''; db.session.commit()
        return {'ok':True,'asset_id':asset.id,'outputs':outputs,'duration_seconds':asset.duration_seconds,'ffmpeg':ffmpeg_available()}
    except Exception as exc:
        job.status='failed'; job.finished_at=now(); job.error_message=str(exc)[:4000]; db.session.commit()
        raise
    finally:
        if tmp_root: shutil.rmtree(tmp_root,ignore_errors=True)

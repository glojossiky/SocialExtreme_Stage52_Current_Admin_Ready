import hashlib, os, secrets
from datetime import datetime, timedelta
from pathlib import Path
from flask import Blueprint, current_app, abort, jsonify, send_file, url_for
from flask_login import login_required, current_user
from . import db
from .models import MediaAsset

bp=Blueprint("media_delivery",__name__,url_prefix="/media-delivery")
VARIANT_PRESETS={"thumb":{"width":320,"quality":72},"small":{"width":640,"quality":76},"medium":{"width":1280,"quality":80},"large":{"width":1920,"quality":84}}
def media_root():
    root=Path(current_app.config["UPLOAD_FOLDER"]); root.mkdir(parents=True,exist_ok=True); (root/"variants").mkdir(exist_ok=True); return root
def cdn_base(): return os.getenv("CDN_BASE_URL","").rstrip("/")
def delivery_url(asset,variant=None,private=False):
    base=cdn_base()
    if base and not private:
        path=f"media/{asset.stored_name}" if not variant else f"media/variants/{asset.id}/{variant}.webp"
        return f"{base}/{path}"
    return url_for("media_delivery.variant" if variant else "media_delivery.file",asset_id=asset.id,**({"variant":variant} if variant else {}))
def _image_variant(asset,variant):
    from PIL import Image, ImageOps
    src=media_root()/asset.stored_name; preset=VARIANT_PRESETS.get(variant)
    if not src.exists() or not preset: return None
    outdir=media_root()/"variants"/str(asset.id); outdir.mkdir(parents=True,exist_ok=True); out=outdir/f"{variant}.webp"
    with Image.open(src) as im:
        im=ImageOps.exif_transpose(im)
        if im.mode not in ("RGB","RGBA"): im=im.convert("RGBA")
        ratio=min(1.0,preset["width"]/max(im.width,1)); size=(max(1,round(im.width*ratio)),max(1,round(im.height*ratio)))
        if size!=im.size: im=im.resize(size,Image.Resampling.LANCZOS)
        im.save(out,"WEBP",quality=preset["quality"],method=6)
    return out
def optimize_image(asset_id):
    asset=db.session.get(MediaAsset,asset_id)
    if not asset or asset.media_type!="image": return []
    made=[]
    for name in VARIANT_PRESETS:
        try:
            if _image_variant(asset,name): made.append(name)
        except Exception as exc: current_app.logger.warning("media variant failed %s/%s: %s",asset.id,name,exc)
    return made
def signed_media_token(asset_id,expires_minutes=15):
    exp=int((datetime.utcnow()+timedelta(minutes=expires_minutes)).timestamp()); raw=f"{asset_id}:{exp}".encode(); secret=current_app.config.get("SECRET_KEY","dev-only").encode(); sig=hashlib.sha256(secret+b"|"+raw).hexdigest(); return f"{exp}.{sig}"
def verify_media_token(asset_id,token):
    try:
        exp,sig=token.split(".",1); exp=int(exp)
        if exp<int(datetime.utcnow().timestamp()): return False
        raw=f"{asset_id}:{exp}".encode(); secret=current_app.config.get("SECRET_KEY","dev-only").encode(); return secrets.compare_digest(sig,hashlib.sha256(secret+b"|"+raw).hexdigest())
    except Exception: return False
@bp.get("/api/<int:asset_id>")
@login_required
def asset_api(asset_id):
    asset=db.session.get(MediaAsset,asset_id) or abort(404)
    if asset.owner_id!=current_user.id: abort(403)
    variants={n:delivery_url(asset,n) for n in VARIANT_PRESETS if (media_root()/"variants"/str(asset.id)/f"{n}.webp").exists()}
    return jsonify(id=asset.id,type=asset.media_type,mime=asset.mime_type,size=asset.size_bytes,width=asset.width,height=asset.height,duration_seconds=asset.duration_seconds,original_url=delivery_url(asset,private=True),variants=variants,optimized=bool(variants),cdn_enabled=bool(cdn_base()))
@bp.post("/optimize/<int:asset_id>")
@login_required
def optimize(asset_id):
    asset=db.session.get(MediaAsset,asset_id) or abort(404)
    if asset.owner_id!=current_user.id: abort(403)
    if asset.media_type=="image": return jsonify(ok=True,variants=optimize_image(asset.id))
    return jsonify(ok=True,queued=True,message="Video/audio optimization belongs in the background media worker.")
@bp.get("/file/<int:asset_id>")
@login_required
def file(asset_id):
    asset=db.session.get(MediaAsset,asset_id) or abort(404)
    if asset.owner_id!=current_user.id: abort(403)
    path=media_root()/asset.stored_name
    if not path.exists(): abort(404)
    r=send_file(path,mimetype=asset.mime_type,conditional=True,max_age=3600); r.headers["Cache-Control"]="private, max-age=3600"; return r
@bp.get("/variant/<int:asset_id>/<variant>")
def variant(asset_id,variant):
    asset=db.session.get(MediaAsset,asset_id) or abort(404)
    if asset.media_type!="image" or variant not in VARIANT_PRESETS: abort(404)
    path=media_root()/"variants"/str(asset.id)/f"{variant}.webp"
    if not path.exists():
        if not current_user.is_authenticated or current_user.id!=asset.owner_id: abort(404)
        if not _image_variant(asset,variant): abort(404)
    r=send_file(path,mimetype="image/webp",conditional=True,max_age=31536000,etag=True); r.headers["Cache-Control"]="public, max-age=31536000, immutable"; return r
@bp.get("/signed/<int:asset_id>/<token>")
def signed(asset_id,token):
    if not verify_media_token(asset_id,token): abort(403)
    asset=db.session.get(MediaAsset,asset_id) or abort(404); path=media_root()/asset.stored_name
    if not path.exists(): abort(404)
    r=send_file(path,mimetype=asset.mime_type,conditional=True); r.headers["Cache-Control"]="private, max-age=300"; return r

"""Stage 37 cloud media adapters.

Secrets stay server-side. Local storage remains the development fallback; production
uses S3-compatible object storage and optional CDN URL rewriting.
"""
import os, mimetypes
from pathlib import Path
from urllib.parse import quote

class ObjectStorage:
    def put_file(self, local_path, key, content_type=None): raise NotImplementedError
    def delete(self, key): raise NotImplementedError
    def public_url(self, key): raise NotImplementedError
    def download_file(self, key, destination): raise NotImplementedError

class LocalObjectStorage(ObjectStorage):
    def __init__(self, root): self.root=Path(root); self.root.mkdir(parents=True, exist_ok=True)
    def put_file(self, local_path, key, content_type=None):
        target=self.root/key; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(Path(local_path).read_bytes()); return str(target)
    def delete(self, key):
        p=self.root/key
        if p.exists(): p.unlink()
    def public_url(self, key): return f"/media-delivery/file/{quote(str(key))}"
    def download_file(self, key, destination):
        src=self.root/key; Path(destination).write_bytes(src.read_bytes())

class S3ObjectStorage(ObjectStorage):
    def __init__(self):
        import boto3
        self.bucket=os.environ['OBJECT_STORAGE_BUCKET']; self.region=os.getenv('OBJECT_STORAGE_REGION','us-east-1')
        self.endpoint=os.getenv('OBJECT_STORAGE_ENDPOINT','').strip() or None
        self.client=boto3.client('s3', region_name=self.region, endpoint_url=self.endpoint)
        self.cdn=os.getenv('CDN_BASE_URL','').rstrip('/')
    def put_file(self, local_path, key, content_type=None):
        extra={'ContentType':content_type} if content_type else {}
        self.client.upload_file(str(local_path), self.bucket, key, ExtraArgs=extra); return self.public_url(key)
    def delete(self, key): self.client.delete_object(Bucket=self.bucket, Key=key)
    def download_file(self, key, destination): self.client.download_file(self.bucket, key, str(destination))
    def public_url(self, key):
        if self.cdn: return f"{self.cdn}/{quote(key)}"
        return self.client.generate_presigned_url('get_object', Params={'Bucket':self.bucket,'Key':key}, ExpiresIn=900)

def get_storage():
    if os.getenv('OBJECT_STORAGE_PROVIDER','local').lower() in {'s3','r2','spaces'}:
        return S3ObjectStorage()
    return LocalObjectStorage(os.getenv('UPLOAD_FOLDER','instance/uploads'))

"""Simple backup helper for PostgreSQL. Use provider-native backups in production too."""
import os, subprocess, datetime
url=os.getenv('DATABASE_URL','')
if not url.startswith(('postgresql://','postgres://')):
    raise SystemExit('DATABASE_URL must be PostgreSQL for this backup script.')
outdir=os.getenv('BACKUP_DIR','./backups'); os.makedirs(outdir,exist_ok=True)
ts=datetime.datetime.utcnow().strftime('%Y%m%d_%H%M%S'); path=os.path.join(outdir,f'social_extreme_{ts}.dump')
subprocess.run(['pg_dump','--format=custom','--file',path,url],check=True)
print(path)

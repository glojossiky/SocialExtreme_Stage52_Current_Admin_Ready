"""Upgrade an existing local Social Extreme SQLite database to Stage 23."""
import os, sqlite3
from pathlib import Path
url=os.getenv('DATABASE_URL','sqlite:///social_extreme.db')
if not url.startswith('sqlite:///'):
    raise SystemExit('This helper is for local SQLite only. Use Alembic/Flask-Migrate for PostgreSQL.')
db_path=Path(url.replace('sqlite:///',''))
if not db_path.is_absolute(): db_path=Path(__file__).resolve().parent/db_path
if not db_path.exists():
    print('No existing database found. The app will create it automatically.')
    raise SystemExit(0)
con=sqlite3.connect(db_path); cur=con.cursor()
def ensure_table_info(table):
    cur.execute(f'PRAGMA table_info({table})'); return {r[1] for r in cur.fetchall()}
def ensure_column(table,column,definition):
    if column not in ensure_table_info(table):
        cur.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}'); print(f'Added {table}.{column}')
# Earlier-stage compatibility columns.
ensure_column('post','visibility',"VARCHAR(20) NOT NULL DEFAULT 'public'")
ensure_column('message','conversation_id','INTEGER')
ensure_column('message','read_at','DATETIME')
ensure_column('message','is_deleted','BOOLEAN NOT NULL DEFAULT 0')
for col, definition in [('ends_at','DATETIME'),('location_type',"VARCHAR(20) NOT NULL DEFAULT 'physical'"),('online_url',"VARCHAR(1000) NOT NULL DEFAULT ''"),('category',"VARCHAR(80) NOT NULL DEFAULT 'General'"),('capacity','INTEGER'),('status',"VARCHAR(30) NOT NULL DEFAULT 'published'"),('cover_url',"VARCHAR(1000) NOT NULL DEFAULT ''"),('updated_at','DATETIME')]:
    ensure_column('event',col,definition)
# Stage 11/12 user security fields.
for col, definition in [('email_verified','BOOLEAN NOT NULL DEFAULT 0'),('two_factor_enabled','BOOLEAN NOT NULL DEFAULT 0'),('two_factor_secret','VARCHAR(64)'),('failed_login_count','INTEGER NOT NULL DEFAULT 0'),('locked_until','DATETIME'),('last_login_at','DATETIME'),('last_login_ip',"VARCHAR(64) NOT NULL DEFAULT ''")]:
    ensure_column('user',col,definition)
# Stage 17 Post content fields.
for col, definition in [('content_warning',"VARCHAR(200) NOT NULL DEFAULT ''"),('allow_comments',"BOOLEAN NOT NULL DEFAULT 1"),('allow_sharing',"BOOLEAN NOT NULL DEFAULT 1"),('edited_at','DATETIME')]:
    ensure_column('post',col,definition)
con.commit(); con.close(); print('Database upgrade complete. New Stage 23 tables are created automatically by the app.')

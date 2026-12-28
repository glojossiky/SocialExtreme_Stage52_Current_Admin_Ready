"""Social Extreme Flask application factory.

Keep extension objects defined before importing modules that depend on them.  This
ordering avoids circular-import failures when realtime/models load at startup.
"""
import os
import time
from collections import defaultdict, deque

import click
from flask import Flask, request
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

# Extensions must exist before imports of models/realtime that use ``from . import db``.
db = SQLAlchemy()
login = LoginManager()
csrf = CSRFProtect()
_rate_hits = defaultdict(deque)

# Realtime imports models and `db`; importing it after the extension definitions is required.
from .realtime import socketio  # noqa: E402


def rate_limit_middleware(app):
    @app.before_request
    def _rate_limit():
        if request.endpoint in {'static','api.health'}: return
        key=(request.remote_addr or 'unknown', request.endpoint or request.path)
        now_ts=time.time(); q=_rate_hits[key]
        while q and now_ts-q[0]>60: q.popleft()
        if len(q)>=120:
            from flask import abort
            abort(429)
        q.append(now_ts)

def create_app():
    """Build the web application and register all feature modules."""
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY', 'dev-only-change-me'),
        SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL', 'sqlite:///social_extreme.db'),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE=os.getenv('SESSION_COOKIE_SAMESITE', 'Lax'),
        SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true',
        MAX_CONTENT_LENGTH=int(os.getenv('MAX_CONTENT_LENGTH', '104857600')),
        UPLOAD_FOLDER=os.getenv('UPLOAD_FOLDER', os.path.join(app.instance_path, 'uploads')),
        APP_ENV=os.getenv('APP_ENV', 'development').lower(),
    )
    if app.config['APP_ENV'] == 'production':
        secret = app.config.get('SECRET_KEY', '')
        if not secret or secret == 'dev-only-change-me' or len(secret) < 32:
            raise RuntimeError('Production startup requires a strong SECRET_KEY of at least 32 characters.')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Configure logging, database pooling and common HTTP headers exactly once.
    from .production import register as register_production
    register_production(app)

    db.init_app(app)
    login.init_app(app)
    csrf.init_app(app)
    allowed_origins = [x.strip() for x in os.getenv('SOCKETIO_CORS_ALLOWED_ORIGINS', '*').split(',') if x.strip()]
    socketio.init_app(app, message_queue=os.getenv('REDIS_URL') or None,
                      cors_allowed_origins=allowed_origins or ['*'])
    login.login_view = 'auth.login'

    # Import feature blueprints only after extensions are configured.
    from .models import User, Notification  # registers every model with SQLAlchemy metadata

    @app.cli.command('create-admin')
    @click.option('--username', prompt=True, help='Username for the administrator account.')
    @click.option('--email', prompt=True, help='Email address for the administrator account.')
    @click.password_option(confirmation_prompt=True, help='Password for the administrator account.')
    def create_admin(username, email, password):
        """Create a new user account with the administrator role."""
        username = username.strip()
        email = email.strip().lower()

        if not username or not email or '@' not in email:
            raise click.ClickException('A username and valid email address are required.')
        if User.query.filter_by(username=username).first() is not None:
            raise click.ClickException(f'Username already exists: {username}')
        if User.query.filter_by(email=email).first() is not None:
            raise click.ClickException(f'Email already exists: {email}')

        user = User(username=username, email=email, role='admin')
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f'Administrator account created for {username} ({email}).')

    from .auth import bp as auth
    from .api import bp as api
    from .web import bp as web
    from .media import bp as media
    from .community import bp as community
    from .organisations import bp as org
    from .messaging import bp as messaging
    from .marketplace import bp as marketplace
    from .events import bp as events
    from .payments import bp as payments
    from .tokens import bp as tokens
    from .creator import bp as creator
    from .creator_monetization import bp as creator_monetization
    from .creator_studio_pro import bp as creator_studio_pro
    from .creator_economy_stage48 import bp as creator_economy_stage48
    from .mobile_creator_monetization import bp as mobile_creator_monetization
    from .media_broadcast import bp as media_broadcast
    from .live import bp as live
    from .broadcast_pro import bp as broadcast_pro
    from .community_advanced import bp as community_advanced
    from .org_advanced import bp as org_advanced
    from .admin import bp as admin
    from .mobile import bp as mobile
    from .mobile_api import bp as mobile_api
    from .mobile_media import bp as mobile_media
    from .mobile_stage35 import bp as mobile_stage35
    from .mobile_stage37 import bp as mobile_stage37
    from .mobile_advanced import bp as mobile_advanced
    from .mobile_stage44 import bp as mobile_stage44
    from .mobile_stage45 import bp as mobile_stage45
    from .financial_production import bp as financial_production
    from .discovery import bp as discovery
    from .trending import bp as trending
    from .identity import bp as identity
    from .company import bp as company
    from .trust_safety import bp as trust_safety
    from .advertising import bp as advertising
    from .advertising_stage49 import bp as advertising_stage49
    from .enterprise_scaling import bp as enterprise_scaling
    from .microservices_stage51 import bp as microservices_stage51
    from .media_delivery import bp as media_delivery
    from .media_platform import bp as media_platform
    from .media_processing_api import bp as media_processing_api
    from .live_streaming import bp as live_streaming
    from .live_advanced import bp as live_advanced
    from .live_studio import bp as live_studio
    from .live_engagement import bp as live_engagement
    from .api_gateway_stage52 import bp as api_gateway_stage52
    from .observability_stage52 import bp as observability_stage52, init_trace
    from .observability_stage53 import register as register_observability_stage53

    blueprints = [
        media_processing_api, live_streaming, live_advanced, live_studio, live_engagement,
        auth, api, web, media_delivery, media_platform, media, community, org, messaging,
        marketplace, events, payments, tokens, creator, creator_monetization,
        creator_studio_pro, creator_economy_stage48, mobile_creator_monetization,
        media_broadcast, live, broadcast_pro, community_advanced, org_advanced, admin,
        mobile, mobile_api, mobile_media, mobile_stage35, mobile_stage37, mobile_advanced,
        mobile_stage44, mobile_stage45, financial_production, discovery, trending, identity,
        company, trust_safety, advertising, advertising_stage49, enterprise_scaling,
        microservices_stage51, api_gateway_stage52, observability_stage52,
    ]
    csrf.exempt(mobile_api)  # Native API uses bearer tokens, not browser cookie auth.
    csrf.exempt(financial_production)  # Financial mobile API also uses bearer tokens.
    for blueprint in blueprints:
        app.register_blueprint(blueprint)

    # Add trace/correlation IDs after the common production request context is installed.
    init_trace(app)
    register_observability_stage53(app)

    @login.user_loader
    def load_user(user_id):
        try:
            user = db.session.get(User, int(user_id))
            # Do not restore sessions for accounts disabled by a moderator/admin.
            return user if user is not None and user.is_active_account else None
        except (TypeError, ValueError):
            return None

    @app.context_processor
    def inject_notification_count():
        from flask_login import current_user

        def unread_notification_count():
            if not current_user.is_authenticated:
                return 0
            return Notification.query.filter_by(user_id=current_user.id, is_read=False).count()

        return {'unread_notification_count': unread_notification_count}

    # Local development is zero-configuration. Production schemas should be applied
    # with real migrations; CREATE TABLE IF NOT EXISTS is not a schema migration.
    if app.config['APP_ENV'] != 'production' or os.getenv('AUTO_CREATE_DB', 'false').lower() == 'true':
        with app.app_context():
            db.create_all()

    return app

import pytest

from app import create_app, db
from app.models import User


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'test')
    monkeypatch.setenv('DATABASE_URL', 'sqlite://')
    monkeypatch.setenv('SECRET_KEY', 'stage54-test-secret-key-with-enough-length')
    monkeypatch.setenv('UPTIME_CHECKS', '[]')
    monkeypatch.setenv('PAYMENT_PROVIDER', 'sandbox')
    monkeypatch.setenv('PAYMENT_WEBHOOK_SECRET', 'stage54-test-webhook-secret')
    for name in (
        'REDIS_URL',
        'OTEL_EXPORTER_OTLP_ENDPOINT',
        'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT',
        'OBSERVABILITY_METRICS_TOKEN',
    ):
        monkeypatch.delenv(name, raising=False)

    flask_app = create_app()
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=True)
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    with app.app_context():
        record = User(username='qa-user', email='qa-user@example.invalid', role='user')
        record.set_password('qa-password-123')
        db.session.add(record)
        db.session.commit()
        db.session.refresh(record)
        return record


@pytest.fixture
def admin_user(app):
    with app.app_context():
        record = User(username='qa-admin', email='qa-admin@example.invalid', role='admin')
        record.set_password('qa-password-123')
        db.session.add(record)
        db.session.commit()
        db.session.refresh(record)
        return record


@pytest.fixture
def logged_in_client(app, user):
    test_client = app.test_client()
    with test_client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
    return test_client


@pytest.fixture
def admin_client(app, admin_user):
    test_client = app.test_client()
    with test_client.session_transaction() as session:
        session['_user_id'] = str(admin_user.id)
        session['_fresh'] = True
    return test_client

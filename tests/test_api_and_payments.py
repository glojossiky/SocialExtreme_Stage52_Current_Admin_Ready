import hashlib
import hmac
import json
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone

import pytest

from app import db
from app.mobile_api import _token_expired
from app import payments
from app.models import (
    FinancialPayoutRequest,
    PaymentAccount,
    PaymentLedgerEntry,
    PaymentTransaction,
)


def test_payment_amount_and_state_transition_helpers():
    assert payments.minor_from_input('12.34') == 1234
    assert payments.minor_from_input('0') is None
    assert payments.minor_from_input('invalid') is None
    transaction = SimpleNamespace(status='pending')
    payments.ensure_transition(transaction, 'succeeded')
    assert transaction.status == 'succeeded'
    with pytest.raises(ValueError):
        payments.ensure_transition(transaction, 'pending')

def test_mobile_token_expiry_handles_sqlite_naive_datetimes():
    expired = datetime.now(timezone.utc) - timedelta(minutes=1)
    assert _token_expired(expired)
    assert _token_expired(expired.replace(tzinfo=None))
    assert not _token_expired(datetime.now(timezone.utc) + timedelta(minutes=1))


@pytest.mark.api
def test_health_and_mobile_auth_contract(client):
    assert client.get('/api/health/live').status_code == 200
    assert client.get('/api/health/ready').json['status'] == 'ready'
    assert client.get('/financial/api/dashboard').status_code == 401


def _mobile_token(client):
    response = client.post('/api/v1/auth/login', json={
        'identifier': 'qa-user@example.invalid',
        'password': 'qa-password-123',
        'device_fingerprint': 'stage54-qa-device',
        'device_name': 'QA device',
        'platform': 'test',
    })
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.json['access_token']


@pytest.mark.api
@pytest.mark.payment
def test_checkout_webhook_and_payout_are_idempotent(app, client, user):
    token = _mobile_token(client)
    headers = {'Authorization': f'Bearer {token}', 'Idempotency-Key': 'stage54-deposit-001'}
    checkout_data = {'amount': '12.50', 'kind': 'deposit'}

    created = client.post('/financial/api/checkout', json=checkout_data, headers=headers)
    assert created.status_code == 201, created.get_data(as_text=True)
    transaction_id = created.json['transaction']['id']
    assert created.json['transaction']['amount_minor'] == 1250
    replay = client.post('/financial/api/checkout', json=checkout_data, headers=headers)
    assert replay.status_code == 200
    assert replay.json['replayed'] is True
    assert replay.json['transaction']['id'] == transaction_id

    with app.app_context():
        transaction = db.session.get(PaymentTransaction, transaction_id)
        reference = transaction.provider_reference

    payload = {
        'id': 'stage54-webhook-event-001',
        'type': 'payment.succeeded',
        'data': {'provider_reference': reference, 'status': 'succeeded'},
    }
    body = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    signature = hmac.new(
        b'stage54-test-webhook-secret',
        body,
        hashlib.sha256,
    ).hexdigest()
    callback = '/financial/webhook/sandbox'
    assert client.post(callback, data=body, headers={
        'X-SocialExtreme-Signature': 'invalid',
    }).status_code == 401
    settled = client.post(callback, data=body, headers={
        'X-SocialExtreme-Signature': signature,
    })
    assert settled.status_code == 200, settled.get_data(as_text=True)
    assert settled.json['processed'] is True
    duplicate = client.post(callback, data=body, headers={
        'X-SocialExtreme-Signature': signature,
    })
    assert duplicate.status_code == 200
    assert duplicate.json['duplicate'] is True

    method = client.post('/financial/api/methods', json={
        'type': 'bank_account',
        'provider': 'sandbox',
        'provider_method_ref': 'sandbox-method-token-001',
        'label': 'QA bank account',
        'last4': '1234',
        'is_default': True,
    }, headers={'Authorization': f'Bearer {token}'})
    assert method.status_code == 201, method.get_data(as_text=True)

    payout_headers = {
        'Authorization': f'Bearer {token}',
        'Idempotency-Key': 'stage54-payout-001',
    }
    payout_data = {'amount': '4.50', 'payment_method_id': method.json['id']}
    payout = client.post('/financial/api/payout', json=payout_data, headers=payout_headers)
    assert payout.status_code == 201, payout.get_data(as_text=True)
    assert payout.json['payout']['status'] == 'risk_review'
    replayed_payout = client.post('/financial/api/payout', json=payout_data, headers=payout_headers)
    assert replayed_payout.status_code == 200
    assert replayed_payout.json['replayed'] is True

    with app.app_context():
        account = PaymentAccount.query.filter_by(user_id=user.id).one()
        assert account.available_minor == 800
        assert account.pending_minor == 450
        assert PaymentLedgerEntry.query.filter_by(
            transaction_id=transaction_id,
            direction='credit',
        ).count() == 1
        assert FinancialPayoutRequest.query.count() == 1

import hashlib
import hmac
import json
import os
import secrets
from functools import wraps
from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from . import db
from .models import (PaymentAccount, PaymentTransaction, PaymentLedgerEntry,
    FinancialPaymentMethod, FinancialTransactionAttempt, FinancialPayoutRequest,
    FinancialHold, FinancialAuditEvent, PayoutRequest, now)

bp = Blueprint('financial_production', __name__, url_prefix='/financial')
PROVIDER = os.getenv('PAYMENT_PROVIDER', 'sandbox').strip().lower()
SUPPORTED_PROVIDERS = {'sandbox', 'paystack', 'flutterwave'}
WEBHOOK_TOLERANCE_SECONDS = int(os.getenv('PAYMENT_WEBHOOK_TOLERANCE_SECONDS', '300'))


def _hash(v): return hashlib.sha256(str(v).encode()).hexdigest()

def _minor(raw):
    try:
        n = float(raw)
        if n <= 0 or n > 10_000_000_000: return None
        return int(round(n * 100))
    except (TypeError, ValueError): return None

def _audit(event_type, entity_type, entity_id, user_id=None, amount=None, currency='NGN', idem=None, details=None, actor_id=None):
    db.session.add(FinancialAuditEvent(user_id=user_id, actor_id=actor_id,
        event_type=event_type, entity_type=entity_type, entity_id=str(entity_id),
        amount_minor=amount, currency=currency, idempotency_key=idem,
        details_json=json.dumps(details or {}, separators=(',', ':'))))

def _account(uid):
    account = PaymentAccount.query.filter_by(user_id=uid).first()
    if not account:
        account = PaymentAccount(user_id=uid, currency='NGN')
        db.session.add(account); db.session.flush()
    return account

def _mobile_auth(fn):
    from .mobile_api import mobile_auth
    return mobile_auth(fn)

def _provider_signature(raw, provider):
    secret = os.getenv(f'{provider.upper()}_WEBHOOK_SECRET') or os.getenv('PAYMENT_WEBHOOK_SECRET', 'sandbox-webhook-secret')
    return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()

def _provider_payload(tx):
    return {'amount_minor': tx.amount_minor, 'currency': tx.currency,
            'reference': tx.provider_reference, 'description': tx.description,
            'provider': tx.provider}

@bp.get('/health')
@login_required
def health():
    return jsonify(provider=PROVIDER, supported=PROVIDER in SUPPORTED_PROVIDERS,
                   webhook_configured=bool(os.getenv(f'{PROVIDER.upper()}_WEBHOOK_SECRET') or os.getenv('PAYMENT_WEBHOOK_SECRET')),
                   live_mode=os.getenv('PAYMENT_LIVE_MODE','false').lower() == 'true')

@bp.get('/api/dashboard')
@_mobile_auth
def mobile_dashboard():
    account = _account(request.mobile_user.id)
    txs = PaymentTransaction.query.filter_by(user_id=request.mobile_user.id).order_by(PaymentTransaction.created_at.desc()).limit(20).all()
    payouts = FinancialPayoutRequest.query.filter_by(user_id=request.mobile_user.id).order_by(FinancialPayoutRequest.created_at.desc()).limit(20).all()
    return jsonify(account={'currency': account.currency, 'available_minor': account.available_minor,
                            'pending_minor': account.pending_minor, 'status': account.status},
        transactions=[{'id':x.id,'kind':x.kind,'status':x.status,'amount_minor':x.amount_minor,'currency':x.currency,
                       'reference':x.provider_reference,'created_at':x.created_at.isoformat()} for x in txs],
        payouts=[{'id':p.id,'status':p.status,'amount_minor':p.amount_minor,'currency':p.currency,
                  'risk_status':p.risk_status,'created_at':p.created_at.isoformat()} for p in payouts])

@bp.get('/api/methods')
@_mobile_auth
def mobile_methods():
    rows = FinancialPaymentMethod.query.filter_by(user_id=request.mobile_user.id).filter(FinancialPaymentMethod.status != 'deleted').all()
    return jsonify(items=[{'id':x.id,'type':x.method_type,'provider':x.provider,'label':x.display_label,
                           'last4':x.last4,'currency':x.currency,'default':x.is_default,'status':x.status} for x in rows])

@bp.post('/api/methods')
@_mobile_auth
def add_method():
    data=request.get_json(silent=True) or {}
    method_type=str(data.get('type','bank_account')).strip().lower()
    provider=str(data.get('provider',PROVIDER)).strip().lower()
    if method_type not in {'bank_account','card','mobile_money'} or provider not in SUPPORTED_PROVIDERS:
        return jsonify(error='invalid_payment_method'),400
    # Never accept raw PAN/CVV/bank credentials. The mobile app sends a provider token only.
    provider_ref=str(data.get('provider_method_ref','')).strip()[:180]
    if not provider_ref or len(provider_ref) < 8:
        return jsonify(error='provider_token_required',message='Send a token/reference created by the payment provider; never send raw card or bank credentials.'),400
    if FinancialPaymentMethod.query.filter_by(provider_method_ref=provider_ref).first():
        return jsonify(error='payment_method_exists'),409
    if bool(data.get('is_default')):
        FinancialPaymentMethod.query.filter_by(user_id=request.mobile_user.id,is_default=True).update({'is_default':False})
    row=FinancialPaymentMethod(user_id=request.mobile_user.id,method_type=method_type,provider=provider,
        provider_method_ref=provider_ref,provider_customer_ref=str(data.get('provider_customer_ref',''))[:180],
        display_label=str(data.get('label','Payment method'))[:180],last4=str(data.get('last4',''))[-4:],
        currency=str(data.get('currency','NGN')).upper()[:3],is_default=bool(data.get('is_default')))
    db.session.add(row); _audit('payment_method_added','payment_method','pending',user_id=request.mobile_user.id,details={'provider':provider,'type':method_type}); db.session.commit()
    return jsonify(id=row.id,status=row.status),201

@bp.post('/api/checkout')
@_mobile_auth
def checkout():
    data=request.get_json(silent=True) or {}
    amount=_minor(data.get('amount'))
    idem=str(request.headers.get('Idempotency-Key') or data.get('idempotency_key') or '').strip()[:160]
    if not amount or not idem: return jsonify(error='amount_and_idempotency_key_required'),400
    existing=PaymentTransaction.query.filter_by(idempotency_key=idem).first()
    if existing:
        if existing.user_id != request.mobile_user.id: return jsonify(error='idempotency_key_conflict'),409
        return jsonify(transaction={'id':existing.id,'status':existing.status,'reference':existing.provider_reference,'amount_minor':existing.amount_minor,'currency':existing.currency},replayed=True),200
    tx=PaymentTransaction(user_id=request.mobile_user.id,kind=str(data.get('kind','deposit'))[:30],status='created',amount_minor=amount,
        currency=str(data.get('currency','NGN')).upper()[:3],provider=PROVIDER,provider_reference=f'SX-{PROVIDER.upper()}-{secrets.token_hex(10).upper()}',
        idempotency_key=idem,description=str(data.get('description','Social Extreme payment'))[:500],metadata_json=json.dumps({'source':str(data.get('source','mobile'))[:50]}))
    db.session.add(tx); db.session.flush()
    db.session.add(FinancialTransactionAttempt(payment_transaction_id=tx.id,provider=PROVIDER,attempt_number=1,status='created',request_hash=_hash(json.dumps(_provider_payload(tx),sort_keys=True))))
    _audit('payment_intent_created','payment_transaction',tx.id,user_id=request.mobile_user.id,amount=amount,currency=tx.currency,idem=idem)
    db.session.commit()
    # In live mode this response is deliberately provider-neutral: an adapter/worker must create the actual provider intent.
    return jsonify(transaction={'id':tx.id,'status':tx.status,'reference':tx.provider_reference,'amount_minor':amount,'currency':tx.currency},
                   provider=PROVIDER, next_action='provider_checkout_required' if PROVIDER!='sandbox' else 'sandbox_webhook'),201

@bp.post('/api/payout')
@_mobile_auth
def payout():
    data=request.get_json(silent=True) or {}
    amount=_minor(data.get('amount')); idem=str(request.headers.get('Idempotency-Key') or data.get('idempotency_key') or '').strip()[:160]
    if not amount or not idem: return jsonify(error='amount_and_idempotency_key_required'),400
    existing=FinancialPayoutRequest.query.filter_by(idempotency_key=idem).first()
    if existing:
        if existing.user_id != request.mobile_user.id: return jsonify(error='idempotency_key_conflict'),409
        return jsonify(payout={'id':existing.id,'status':existing.status,'amount_minor':existing.amount_minor,'risk_status':existing.risk_status},replayed=True),200
    account=_account(request.mobile_user.id)
    if account.status != 'active': return jsonify(error='account_unavailable'),403
    if amount > account.available_minor: return jsonify(error='insufficient_available_balance'),400
    method_id=data.get('payment_method_id')
    method=db.session.get(FinancialPaymentMethod,int(method_id)) if method_id else None
    if not method or method.user_id != request.mobile_user.id or method.status != 'active': return jsonify(error='valid_payment_method_required'),400
    account.available_minor -= amount; account.pending_minor += amount; account.updated_at=now()
    tx=PaymentTransaction(user_id=request.mobile_user.id,kind='payout',status='pending',amount_minor=amount,currency=account.currency,provider=PROVIDER,
        provider_reference=f'SX-PAYOUT-{secrets.token_hex(10).upper()}',idempotency_key='payout:'+idem,description='Mobile payout request')
    db.session.add(tx); db.session.flush()
    db.session.add(PaymentLedgerEntry(account_id=account.id,transaction_id=tx.id,direction='debit',amount_minor=amount,balance_after_minor=account.available_minor,
        reference='HOLD-'+secrets.token_hex(12).upper()))
    payout=FinancialPayoutRequest(user_id=request.mobile_user.id,payment_account_id=account.id,payment_method_id=method.id,payment_transaction_id=tx.id,
        amount_minor=amount,currency=account.currency,status='risk_review',idempotency_key=idem,risk_status='pending')
    db.session.add(payout)
    _audit('payout_requested','financial_payout',payout.id,user_id=request.mobile_user.id,amount=amount,currency=account.currency,idem=idem)
    db.session.commit()
    return jsonify(payout={'id':payout.id,'status':payout.status,'risk_status':payout.risk_status,'amount_minor':amount,'currency':account.currency}),201

@bp.post('/webhook/<provider>')
def webhook(provider):
    provider=provider.lower().strip()
    if provider not in SUPPORTED_PROVIDERS: return jsonify(error='unsupported_provider'),404
    raw=request.get_data(cache=False); signature=request.headers.get('X-SocialExtreme-Signature','')
    expected=_provider_signature(raw,provider)
    if not signature or not hmac.compare_digest(signature,expected): return jsonify(error='invalid_signature'),401
    try: payload=json.loads(raw.decode('utf-8'))
    except Exception: return jsonify(error='invalid_json'),400
    event_id=str(payload.get('id') or payload.get('event_id') or '').strip()
    if not event_id: return jsonify(error='event_id_required'),400
    from .models import PaymentWebhookEvent
    if PaymentWebhookEvent.query.filter_by(provider_event_id=f'{provider}:{event_id}').first(): return jsonify(ok=True,duplicate=True)
    event=PaymentWebhookEvent(provider=provider,provider_event_id=f'{provider}:{event_id}',event_type=str(payload.get('type','unknown'))[:100],signature_valid=True,payload_json=raw.decode('utf-8'))
    db.session.add(event)
    reference=str((payload.get('data') or {}).get('provider_reference') or payload.get('reference') or '')
    tx=PaymentTransaction.query.filter_by(provider_reference=reference).first() if reference else None
    if tx:
        status=str((payload.get('data') or {}).get('status') or payload.get('status') or '').lower()
        if status in {'succeeded','success','successful','completed'} and tx.status in {'created','pending'}:
            tx.status='succeeded'; tx.updated_at=now(); event.status='processed'; event.processed_at=now()
            attempt=FinancialTransactionAttempt.query.filter_by(payment_transaction_id=tx.id).order_by(FinancialTransactionAttempt.attempt_number.desc()).first()
            if attempt: attempt.status='succeeded'; attempt.completed_at=now(); attempt.provider_reference=reference
            # Credit only deposit-like transactions. Purchases/payouts are settled by their dedicated workflows.
            if tx.kind in {'deposit','wallet_deposit','creator_funding'} and not PaymentLedgerEntry.query.filter_by(transaction_id=tx.id,direction='credit').first():
                account=_account(tx.user_id); account.available_minor += tx.amount_minor; account.updated_at=now()
                db.session.add(PaymentLedgerEntry(account_id=account.id,transaction_id=tx.id,direction='credit',amount_minor=tx.amount_minor,balance_after_minor=account.available_minor,reference='CREDIT-'+secrets.token_hex(12).upper()))
                _audit('payment_settled','payment_transaction',tx.id,user_id=tx.user_id,amount=tx.amount_minor,currency=tx.currency)
            if tx.kind=='payout':
                pr=FinancialPayoutRequest.query.filter_by(payment_transaction_id=tx.id).first()
                if pr:
                    account=_account(tx.user_id); account.pending_minor=max(0,account.pending_minor-tx.amount_minor); pr.status='paid'; pr.risk_status='cleared'; pr.updated_at=now()
            db.session.commit(); return jsonify(ok=True,processed=True)
    event.status='ignored'; event.processed_at=now(); db.session.commit(); return jsonify(ok=True,processed=False)

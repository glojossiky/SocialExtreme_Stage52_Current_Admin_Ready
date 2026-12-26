import hashlib
import hmac
import json
import os
import secrets
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from . import db, csrf
from .models import PaymentAccount, PaymentTransaction, PaymentLedgerEntry, PaymentWebhookEvent, PayoutRequest, PaymentRefund, PaymentReconciliation, MarketplaceOrder, Notification, SecurityEvent, now

bp=Blueprint('payments', __name__, url_prefix='/payments')

PROVIDERS={'sandbox'}
TERMINAL={'succeeded','failed','cancelled','refunded'}
TRANSITIONS={
    'created': {'pending','cancelled'},
    'pending': {'succeeded','failed','cancelled'},
    'succeeded': {'refunded'},
    'failed': set(), 'cancelled': set(), 'refunded': set()
}

def account_for(user_id):
    account=PaymentAccount.query.filter_by(user_id=user_id).first()
    if not account:
        account=PaymentAccount(user_id=user_id,currency='NGN')
        db.session.add(account); db.session.flush()
    return account

def metadata(tx):
    try: return json.loads(tx.metadata_json or '{}')
    except Exception: return {}

def audit(event, details='', severity='info'):
    db.session.add(SecurityEvent(user_id=current_user.id if current_user.is_authenticated else None,event_type=event,severity=severity,details=details,ip_address=request.remote_addr or ''))

def minor_from_input(raw):
    try:
        value=float(raw)
        if value <= 0 or value > 10_000_000_000: return None
        return int(round(value*100))
    except (TypeError,ValueError): return None

def ensure_transition(tx, new_status):
    if new_status not in TRANSITIONS.get(tx.status,set()):
        raise ValueError(f'Invalid payment transition: {tx.status} -> {new_status}')
    tx.status=new_status; tx.updated_at=now()

def credit_account(tx):
    account=account_for(tx.user_id)
    if PaymentLedgerEntry.query.filter_by(transaction_id=tx.id,direction='credit').first(): return
    account.available_minor += tx.amount_minor; account.updated_at=now()
    db.session.add(PaymentLedgerEntry(account_id=account.id,transaction_id=tx.id,direction='credit',amount_minor=tx.amount_minor,balance_after_minor=account.available_minor,reference=f'credit:{tx.id}:{secrets.token_hex(6)}'))

def debit_account(tx):
    account=account_for(tx.user_id)
    if account.available_minor < tx.amount_minor: raise ValueError('Insufficient available balance.')
    if PaymentLedgerEntry.query.filter_by(transaction_id=tx.id,direction='debit').first(): return
    account.available_minor -= tx.amount_minor; account.updated_at=now()
    db.session.add(PaymentLedgerEntry(account_id=account.id,transaction_id=tx.id,direction='debit',amount_minor=tx.amount_minor,balance_after_minor=account.available_minor,reference=f'debit:{tx.id}:{secrets.token_hex(6)}'))

def sandbox_signature(raw_body):
    secret=os.getenv('PAYMENT_WEBHOOK_SECRET','sandbox-webhook-secret')
    return hmac.new(secret.encode(),raw_body,hashlib.sha256).hexdigest()

@bp.get('/')
@login_required
def dashboard():
    account=account_for(current_user.id)
    transactions=PaymentTransaction.query.filter_by(user_id=current_user.id).order_by(PaymentTransaction.created_at.desc()).limit(50).all()
    payouts=PayoutRequest.query.filter_by(user_id=current_user.id).order_by(PayoutRequest.created_at.desc()).limit(20).all()
    db.session.commit()
    return render_template('payments.html',account=account,transactions=transactions,payouts=payouts)

@bp.post('/deposit')
@login_required
def deposit():
    amount=minor_from_input(request.form.get('amount'))
    if amount is None: flash('Enter a valid deposit amount greater than zero.','error'); return redirect(url_for('payments.dashboard'))
    idem=request.form.get('idempotency_key','').strip() or secrets.token_urlsafe(18)
    existing=PaymentTransaction.query.filter_by(idempotency_key=idem,user_id=current_user.id).first()
    if existing:
        flash(f'Existing payment intent #{existing.id} reused safely.','success'); return redirect(url_for('payments.dashboard'))
    tx=PaymentTransaction(user_id=current_user.id,kind='deposit',status='pending',amount_minor=amount,currency='NGN',provider='sandbox',provider_reference=f'SBX-{secrets.token_hex(10).upper()}',idempotency_key=idem,description='Sandbox wallet deposit')
    db.session.add(tx); db.session.flush(); audit('payment_intent_created',f'deposit transaction={tx.id}'); db.session.commit()
    flash(f'Sandbox payment intent #{tx.id} created. No real money was charged. Use the sandbox webhook simulator below.','success')
    return redirect(url_for('payments.dashboard'))

@bp.post('/sandbox/succeed/<int:transaction_id>')
@login_required
def sandbox_succeed(transaction_id):
    tx=db.session.get(PaymentTransaction,transaction_id) or abort(404)
    if tx.user_id!=current_user.id: abort(403)
    if tx.provider!='sandbox' or tx.kind!='deposit': abort(400)
    payload={'id':f'evt_{secrets.token_hex(10)}','type':'payment.succeeded','data':{'provider_reference':tx.provider_reference,'status':'succeeded'}}
    body=json.dumps(payload,separators=(',',':')).encode()
    result=_process_webhook('sandbox',body,sandbox_signature(body))
    flash(result[0], 'success' if result[1] else 'error')
    return redirect(url_for('payments.dashboard'))

@bp.post('/order/<int:order_id>/pay')
@login_required
def pay_order(order_id):
    order=db.session.get(MarketplaceOrder,order_id) or abort(404)
    if order.buyer_id!=current_user.id: abort(403)
    if order.status!='accepted': flash('The seller must accept the order before payment can be initiated.','error'); return redirect(url_for('marketplace.my_orders'))
    existing=PaymentTransaction.query.filter_by(order_id=order.id,kind='purchase').filter(PaymentTransaction.status.in_(['created','pending','succeeded'])).first()
    if existing:
        flash(f'Payment transaction #{existing.id} already exists.','success'); return redirect(url_for('payments.dashboard'))
    tx=PaymentTransaction(user_id=current_user.id,order_id=order.id,kind='purchase',status='pending',amount_minor=order.amount_minor,currency=order.currency,provider='sandbox',provider_reference=f'SBX-{secrets.token_hex(10).upper()}',idempotency_key=f'order:{order.id}:{current_user.id}',description=f'Exchange Zone order #{order.id}')
    db.session.add(tx); db.session.flush(); audit('marketplace_payment_intent_created',f'order={order.id} transaction={tx.id}'); db.session.commit()
    flash(f'Sandbox payment intent #{tx.id} created. No real money was charged.','success'); return redirect(url_for('payments.dashboard'))

@bp.post('/withdraw')
@login_required
def withdraw():
    amount=minor_from_input(request.form.get('amount')); destination=request.form.get('destination','').strip()
    if amount is None or not destination or len(destination)>200: flash('Enter a valid withdrawal amount and destination label.','error'); return redirect(url_for('payments.dashboard'))
    account=account_for(current_user.id)
    if account.available_minor < amount: flash('Insufficient available balance.','error'); return redirect(url_for('payments.dashboard'))
    tx=PaymentTransaction(user_id=current_user.id,kind='payout',status='pending',amount_minor=amount,currency=account.currency,provider='sandbox',provider_reference=f'SBX-PAYOUT-{secrets.token_hex(8).upper()}',idempotency_key=f'payout:{current_user.id}:{secrets.token_urlsafe(12)}',description='Sandbox payout')
    db.session.add(tx); db.session.flush()
    try: debit_account(tx)
    except ValueError as e: db.session.rollback(); flash(str(e),'error'); return redirect(url_for('payments.dashboard'))
    payout=PayoutRequest(user_id=current_user.id,payment_transaction_id=tx.id,amount_minor=amount,currency=account.currency,destination_label=destination,status='requested',provider_reference=tx.provider_reference)
    db.session.add(payout); audit('payout_requested',f'payout={payout.id} transaction={tx.id}'); db.session.commit()
    flash(f'Sandbox payout request #{payout.id} recorded. No real transfer was made.','success'); return redirect(url_for('payments.dashboard'))

@bp.get('/transaction/<int:transaction_id>')
@login_required
def transaction(transaction_id):
    tx=db.session.get(PaymentTransaction,transaction_id) or abort(404)
    if tx.user_id!=current_user.id and current_user.role not in {'admin','moderator'}: abort(403)
    entries=PaymentLedgerEntry.query.filter_by(transaction_id=tx.id).order_by(PaymentLedgerEntry.id.asc()).all()
    return render_template('payment_transaction.html',tx=tx,entries=entries,metadata=metadata(tx))

@bp.post('/webhook/<provider>')
@csrf.exempt
def webhook(provider):
    raw=request.get_data(); signature=request.headers.get('X-SocialExtreme-Signature','')
    if provider!='sandbox' or not hmac.compare_digest(signature,sandbox_signature(raw)): return jsonify({'ok':False,'error':'invalid signature'}),401
    message,ok=_process_webhook(provider,raw,signature)
    return jsonify({'ok':ok,'message':message}),200 if ok else 400

def _process_webhook(provider,raw,signature):
    try: payload=json.loads(raw.decode('utf-8'))
    except Exception: return ('Invalid JSON webhook.',False)
    event_id=str(payload.get('id','')).strip(); event_type=str(payload.get('type','')).strip(); data=payload.get('data') or {}
    if not event_id or not event_type: return ('Missing webhook identifiers.',False)
    existing=PaymentWebhookEvent.query.filter_by(provider_event_id=event_id).first()
    if existing: return ('Webhook already processed (idempotent).',True)
    event=PaymentWebhookEvent(provider=provider,provider_event_id=event_id,event_type=event_type,signature_valid=True,payload_json=raw.decode('utf-8'))
    db.session.add(event); db.session.flush()
    ref=str(data.get('provider_reference','')).strip(); tx=PaymentTransaction.query.filter_by(provider_reference=ref).first()
    if not tx: event.status='ignored'; event.processed_at=now(); db.session.commit(); return ('Unknown payment reference recorded for review.',True)
    try:
        if event_type=='payment.succeeded':
            ensure_transition(tx,'succeeded')
            if tx.kind=='deposit': credit_account(tx)
            elif tx.kind=='purchase':
                if PaymentLedgerEntry.query.filter_by(transaction_id=tx.id,direction='debit').first() is None: debit_account(tx)
                if tx.order: tx.order.status='completed'
            elif tx.kind=='payout': pass
            elif tx.kind in {'creator_tip','creator_subscription'}:
                from .models import CreatorTip, CreatorSubscription, CreatorEarning
                fee_bps=1000
                if tx.kind=='creator_tip':
                    obj=CreatorTip.query.filter_by(payment_transaction_id=tx.id).first()
                    if obj:
                        obj.status='completed'
                        cp=obj.creator.creator_profile
                        fee_minor=(tx.amount_minor*cp.platform_fee_bps+9999)//10000
                        net=max(0,tx.amount_minor-fee_minor)
                        ref=f'creator-tip:{obj.id}'
                        if not CreatorEarning.query.filter_by(reference=ref).first():
                            db.session.add(CreatorEarning(creator_id=obj.creator_id,source_type='tip',source_id=obj.id,gross_minor=tx.amount_minor,platform_fee_minor=fee_minor,net_minor=net,currency=tx.currency,status='settled',payment_transaction_id=tx.id,reference=ref,settled_at=now()))
                        db.session.add(Notification(user_id=obj.creator_id,kind='creator_earning',message=f'You received a creator tip of ₦{tx.amount_minor/100:,.2f}.'))
                else:
                    obj=CreatorSubscription.query.filter_by(payment_transaction_id=tx.id).first()
                    if obj:
                        obj.status='active'; obj.current_period_end=now()+timedelta(days=30)
                        cp=obj.creator.creator_profile
                        fee_minor=(tx.amount_minor*cp.platform_fee_bps+9999)//10000
                        net=max(0,tx.amount_minor-fee_minor)
                        ref=f'creator-subscription:{obj.id}:{tx.id}'
                        if not CreatorEarning.query.filter_by(reference=ref).first():
                            db.session.add(CreatorEarning(creator_id=obj.creator_id,source_type='subscription',source_id=obj.id,gross_minor=tx.amount_minor,platform_fee_minor=fee_minor,net_minor=net,currency=tx.currency,status='settled',payment_transaction_id=tx.id,reference=ref,settled_at=now()))
                        db.session.add(Notification(user_id=obj.creator_id,kind='creator_earning',message=f'You received a subscription payment of ₦{tx.amount_minor/100:,.2f}.'))
            event.status='processed'
        elif event_type=='payment.failed': ensure_transition(tx,'failed'); event.status='processed'
        else: event.status='ignored'
        event.processed_at=now(); db.session.add(Notification(user_id=tx.user_id,kind='payment_update',message=f'Payment #{tx.id} is now {tx.status}.')); db.session.commit()
        return (f'Payment #{tx.id} processed as {tx.status}.',True)
    except Exception as exc:
        db.session.rollback(); return (f'Payment could not be processed: {exc}',False)

@bp.get('/api/account')
@login_required
def api_account():
    account=account_for(current_user.id); db.session.commit()
    return {'currency':account.currency,'available_minor':account.available_minor,'pending_minor':account.pending_minor,'status':account.status}

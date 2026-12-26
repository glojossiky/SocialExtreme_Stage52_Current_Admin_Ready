import json
import secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import login_required, current_user
from . import db, csrf
from .models import TokenWallet, TokenLedgerEntry, TokenTransfer, TokenReward, TokenRedeemRequest, User, Notification, SecurityEvent, now

bp=Blueprint('tokens', __name__, url_prefix='/tokens')
TOKEN_CODE='SXT'
MAX_TRANSFER=100_000_000_000
# Sandbox/reference rate only. It is deliberately not presented as a live market rate.
DEFAULT_RATE_MINOR_PER_TOKEN=100

def wallet_for(user_id):
    wallet=TokenWallet.query.filter_by(user_id=user_id).first()
    if not wallet:
        wallet=TokenWallet(user_id=user_id,token_code=TOKEN_CODE)
        db.session.add(wallet); db.session.flush()
    return wallet

def audit(event, details='', severity='info'):
    db.session.add(SecurityEvent(user_id=current_user.id if current_user.is_authenticated else None,event_type=event,severity=severity,details=details,ip_address=request.remote_addr or ''))

def positive_int(raw, maximum=MAX_TRANSFER):
    try:
        n=int(raw)
        return n if 0 < n <= maximum else None
    except (TypeError,ValueError):
        return None

def record(wallet, direction, amount, tx_type, reference, counterparty_user_id=None, metadata=None):
    if amount <= 0: raise ValueError('Token amount must be greater than zero.')
    if direction=='credit':
        wallet.available_units += amount
    elif direction=='debit':
        if wallet.available_units < amount: raise ValueError('Insufficient Social Token balance.')
        wallet.available_units -= amount
    else:
        raise ValueError('Unsupported ledger direction.')
    wallet.updated_at=now()
    db.session.add(TokenLedgerEntry(wallet_id=wallet.id,user_id=wallet.user_id,direction=direction,amount_units=amount,available_after_units=wallet.available_units,transaction_type=tx_type,reference=reference,counterparty_user_id=counterparty_user_id,metadata_json=json.dumps(metadata or {})))

def ledger_sum(wallet_id):
    entries=TokenLedgerEntry.query.filter_by(wallet_id=wallet_id).all()
    balance=0
    for e in entries:
        if e.direction=='credit': balance += e.amount_units
        elif e.direction=='debit': balance -= e.amount_units
    return balance

@bp.get('/')
@login_required
def dashboard():
    wallet=wallet_for(current_user.id)
    entries=TokenLedgerEntry.query.filter_by(wallet_id=wallet.id).order_by(TokenLedgerEntry.created_at.desc()).limit(50).all()
    transfers=TokenTransfer.query.filter((TokenTransfer.sender_id==current_user.id)|(TokenTransfer.recipient_id==current_user.id)).order_by(TokenTransfer.created_at.desc()).limit(20).all()
    redeems=TokenRedeemRequest.query.filter_by(user_id=current_user.id).order_by(TokenRedeemRequest.created_at.desc()).limit(20).all()
    db.session.commit()
    return render_template('tokens.html',wallet=wallet,entries=entries,transfers=transfers,redeems=redeems,reference_rate=DEFAULT_RATE_MINOR_PER_TOKEN)

@bp.post('/transfer')
@login_required
def transfer():
    username=request.form.get('username','').strip().lower(); amount=positive_int(request.form.get('amount')); note=request.form.get('note','').strip()[:500]
    recipient=User.query.filter_by(username=username).first()
    if not recipient or recipient.id==current_user.id: flash('Choose a valid recipient who is not yourself.','error'); return redirect(url_for('tokens.dashboard'))
    if not amount: flash('Enter a valid Social Token amount.','error'); return redirect(url_for('tokens.dashboard'))
    idem=request.form.get('idempotency_key','').strip() or secrets.token_urlsafe(18)
    existing=TokenTransfer.query.filter_by(idempotency_key=idem).first()
    if existing: flash(f'Transfer #{existing.id} already exists; duplicate request was ignored.','success'); return redirect(url_for('tokens.dashboard'))
    sender=wallet_for(current_user.id); receiver=wallet_for(recipient.id)
    try:
        transfer_obj=TokenTransfer(sender_id=current_user.id,recipient_id=recipient.id,amount_units=amount,idempotency_key=idem,note=note)
        db.session.add(transfer_obj); db.session.flush()
        record(sender,'debit',amount,'transfer_sent',f'transfer:{transfer_obj.id}:sender',recipient.id,{'transfer_id':transfer_obj.id})
        record(receiver,'credit',amount,'transfer_received',f'transfer:{transfer_obj.id}:receiver',current_user.id,{'transfer_id':transfer_obj.id})
        db.session.add(Notification(user_id=recipient.id,kind='token_transfer',message=f'You received {amount} SXT from @{current_user.username}.'))
        audit('token_transfer',f'transfer={transfer_obj.id} amount={amount} recipient={recipient.id}')
        db.session.commit()
        flash(f'{amount} SXT transferred to @{recipient.username}.','success')
    except Exception as exc:
        db.session.rollback(); flash(str(exc),'error')
    return redirect(url_for('tokens.dashboard'))

@bp.post('/redeem')
@login_required
def redeem():
    amount=positive_int(request.form.get('amount'))
    if not amount: flash('Enter a valid token amount.','error'); return redirect(url_for('tokens.dashboard'))
    wallet=wallet_for(current_user.id)
    if wallet.available_units < amount: flash('Insufficient Social Token balance.','error'); return redirect(url_for('tokens.dashboard'))
    # Locking is represented by a debit from available balance plus a pending redeem request.
    req=TokenRedeemRequest(user_id=current_user.id,amount_units=amount,currency='NGN',rate_minor_per_token=DEFAULT_RATE_MINOR_PER_TOKEN,fiat_amount_minor=amount*DEFAULT_RATE_MINOR_PER_TOKEN,status='requested')
    db.session.add(req); db.session.flush()
    try:
        record(wallet,'debit',amount,'redeem_lock',f'redeem:{req.id}:lock',metadata={'redeem_id':req.id,'rate_minor_per_token':DEFAULT_RATE_MINOR_PER_TOKEN})
        audit('token_redeem_requested',f'redeem={req.id} amount={amount}')
        db.session.commit()
        flash(f'Redeem request #{req.id} created for {amount} SXT. No cash payout was made.','success')
    except Exception as exc:
        db.session.rollback(); flash(str(exc),'error')
    return redirect(url_for('tokens.dashboard'))

@bp.get('/api/wallet')
@login_required
def api_wallet():
    wallet=wallet_for(current_user.id); db.session.commit()
    return {'token':TOKEN_CODE,'available_units':wallet.available_units,'locked_units':wallet.locked_units,'status':wallet.status,'ledger_derived_balance':ledger_sum(wallet.id)}

@bp.post('/api/transfer')
@login_required
@csrf.exempt
def api_transfer():
    # API clients should provide their own authenticated session/token layer in production.
    recipient=User.query.filter_by(username=str((request.json or {}).get('username','')).strip().lower()).first()
    amount=positive_int((request.json or {}).get('amount'))
    if not recipient or recipient.id==current_user.id or not amount: return {'ok':False,'error':'Invalid recipient or amount.'},400
    idem=request.headers.get('Idempotency-Key','').strip() or secrets.token_urlsafe(18)
    if TokenTransfer.query.filter_by(idempotency_key=idem).first(): return {'ok':True,'duplicate':True}
    sender=wallet_for(current_user.id); receiver=wallet_for(recipient.id); obj=TokenTransfer(sender_id=current_user.id,recipient_id=recipient.id,amount_units=amount,idempotency_key=idem,note='API transfer')
    db.session.add(obj); db.session.flush()
    try:
        record(sender,'debit',amount,'transfer_sent',f'transfer:{obj.id}:sender',recipient.id)
        record(receiver,'credit',amount,'transfer_received',f'transfer:{obj.id}:receiver',current_user.id)
        db.session.add(Notification(user_id=recipient.id,kind='token_transfer',message=f'You received {amount} SXT from @{current_user.username}.'))
        db.session.commit(); return {'ok':True,'transfer_id':obj.id,'amount_units':amount}
    except Exception as exc:
        db.session.rollback(); return {'ok':False,'error':str(exc)},400

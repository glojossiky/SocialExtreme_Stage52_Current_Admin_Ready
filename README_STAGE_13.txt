Social Extreme — Stage 13
=========================
Payments Architecture

New capabilities:
- Provider-neutral PaymentAccount and auditable payment transaction records
- Minor-unit money storage (NGN kobo) instead of floating-point balances
- Idempotency keys for payment intents
- Provider references and transaction state machine
- Webhook event storage with HMAC signature verification and idempotent processing
- Immutable-style payment ledger entries for balance movements
- Sandbox deposit simulation (no real money)
- Sandbox payout/withdrawal requests (no real bank transfer)
- Exchange Zone accepted-order payment intent workflow
- Payment transaction detail page
- Payment security/audit events
- Payment notifications
- Reconciliation model foundation
- Refund model foundation

Run:
  py -m venv venv
  venv\\Scripts\\activate
  pip install -r requirements.txt
  py upgrade_db.py
  py run.py

Open:
  http://127.0.0.1:5000/payments/

Sandbox webhook endpoint:
  POST /payments/webhook/sandbox
  Header: X-SocialExtreme-Signature
  Secret: PAYMENT_WEBHOOK_SECRET (defaults to sandbox-webhook-secret for local development)

Important:
This stage does NOT connect to a live payment provider and does NOT move real money.
Before production, configure an appropriate payment provider, verify webhook signatures,
use HTTPS, protect secrets, add reconciliation jobs, fraud/risk controls, KYC/AML where applicable,
proper migrations, accounting controls, and obtain professional Nigerian regulatory/compliance advice
for any wallet, token, withdrawal, or stored-value functionality.

Social Extreme — Stage 14: Social Token Economy & Ledger

New features:
- SXT Social Token wallet per user.
- Separate token economy from NGN payment accounts.
- Auditable token ledger with credit/debit entries and balance snapshots.
- User-to-user SXT transfers with idempotency keys.
- Token reward model for future creator/community rewards.
- Token redemption request model with a development/reference NGN rate.
- Redemption requests reserve value by debiting the available token balance; no cash payout is made in Stage 14.
- Wallet API: GET /tokens/api/wallet
- Transfer API: POST /tokens/api/transfer
- Token dashboard: /tokens/
- No admin endpoint can directly set a token balance.

Important:
Stage 14 does NOT represent a live exchange rate and does NOT move real money. Real-money token conversion requires a production payment/payout provider, immutable reconciliation, fraud/KYC/AML controls where applicable, secure custody/ledger design, and professional legal/compliance review before launch.

Windows:
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py upgrade_db.py
py run.py

Open:
http://127.0.0.1:5000/tokens/

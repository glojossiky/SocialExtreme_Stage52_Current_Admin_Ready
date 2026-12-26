# Social Extreme — Stage 45 Advanced Payment & Financial Productionization

This financial track hardens the existing payment/token/creator economy foundation without pretending that real funds move automatically.

## Added
- Provider-neutral financial production service for sandbox, Paystack and Flutterwave adapters.
- Strict idempotency keys for mobile checkout and payout requests.
- Provider-token-only payment-method vaulting: raw card numbers, CVV and bank credentials are never accepted by Social Extreme.
- Transaction-attempt tracking and retry/audit foundation.
- Unified mobile financial dashboard API.
- Mobile payment-method API.
- Mobile checkout/payment-intent API.
- Mobile payout request workflow with balance reservation and risk-review state.
- Signed provider webhook endpoint with duplicate-event protection.
- Financial holds, payout requests and immutable-style financial audit records.
- Provider/live-mode environment controls.

## Important production boundary
Real money is NOT moved by this package by itself. Before production, configure an approved payment provider, merchant/business verification, settlement bank account, webhook secret, HTTPS, fraud controls, reconciliation, tax/accounting processes and applicable Nigerian regulatory/legal requirements.

The application deliberately does not accept raw card PAN/CVV or raw bank credentials. The mobile client must use a provider's secure checkout/tokenization flow and send only a provider reference/token.

## New APIs
- `GET /financial/api/dashboard`
- `GET /financial/api/methods`
- `POST /financial/api/methods`
- `POST /financial/api/checkout`
- `POST /financial/api/payout`
- `POST /financial/webhook/<provider>`
- `GET /financial/health` (browser-authenticated diagnostic)

## Environment
- `PAYMENT_PROVIDER=sandbox|paystack|flutterwave`
- `PAYMENT_LIVE_MODE=false` until production approval
- `PAYMENT_WEBHOOK_SECRET=` fallback secret
- `PAYSTACK_WEBHOOK_SECRET=` optional provider secret
- `FLUTTERWAVE_WEBHOOK_SECRET=` optional provider secret
- `PAYMENT_WEBHOOK_TOLERANCE_SECONDS=300`

Provider SDK/API calls remain an adapter boundary. Do not put provider secret keys in Android/iOS source code.

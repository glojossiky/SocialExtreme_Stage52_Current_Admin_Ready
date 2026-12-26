# Social Extreme Stage 46 — Advanced Creator Monetization

Adds an auditable creator economy layer on top of the Stage 45 financial system.

## Features
- Creator monetization dashboard API
- Creator tips with idempotent payment intents
- Paid creator subscriptions with provider-neutral checkout intents
- Secure live gifts using the SXT ledger (sender debit + creator credit)
- Creator earnings/settled/pending/available calculations
- Subscriber reporting
- Supporter badge and paid-question data model foundation
- Mobile creator monetization APIs for Android/iOS
- Native Android/iOS creator monetization screens
- Server-authoritative balances and financial status

## Financial safety
No client-side balance is authoritative. Real-money actions remain provider-backed/sandbox until live credentials, merchant onboarding, webhooks, reconciliation, fraud/risk controls, KYC/KYB and applicable legal/compliance requirements are configured.

## Mobile APIs
- `GET /api/v1/creator/dashboard`
- `GET /api/v1/creator/earnings`
- `GET /api/v1/creator/subscribers`
- `POST /api/v1/creator/tip`
- `POST /api/v1/creator/subscription`
- `POST /api/v1/creator/live-gift`

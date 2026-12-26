# Social Extreme — Stage 48: Creator Economy Marketplace & Subscription Engine

Built on Stage 47 Creator Studio Pro.

## Major additions
- Recurring creator subscription contracts
- Membership tier checkout and subscription lifecycle
- Initial charge + renewal-charge architecture
- Upgrade/downgrade with next-cycle effective pricing
- Cancellation at period end and resume
- Subscription entitlement checks for exclusive posts
- Subscriber-only live access entitlement endpoint
- Paid creator content purchase/unlock workflow
- Paid-question refund request workflow
- Creator supporter badge activation
- Creator earnings integration for subscriptions and paid content
- Offer redemption/discount foundation
- Idempotent subscription/payment events
- Provider-neutral subscription webhooks
- Failed-payment -> `past_due` state
- Renewal worker function for Celery/scheduler integration
- Reconciliation records for subscription monetization
- Mobile subscription plans, subscribe, cancel, change-tier and subscription list APIs

## Important production boundary
The package uses the existing sandbox/provider-neutral payment architecture. It does **not** claim live Paystack/Flutterwave settlement. Production adapters must verify provider signatures, map provider subscription IDs, use secure tokenized payment methods, and run renewal jobs through Celery/managed scheduling.

## Main routes
- `/creator-economy/plans/<username>`
- `/creator-economy/subscribe/<tier_id>`
- `/creator-economy/contracts/<id>/change-tier`
- `/creator-economy/contracts/<id>/cancel`
- `/creator-economy/contracts/<id>/resume`
- `/creator-economy/mine`
- `/creator-economy/entitlement/post/<post_id>`
- `/creator-economy/live/<broadcast_id>/entitlement`
- `/creator-economy/paid-content/<content_id>/purchase`
- `/creator-economy/paid-questions/<question_id>/refund`
- `/creator-economy/reconcile`
- `/creator-economy/webhook/<provider>`

## Mobile
- `/creator-economy/api/plans/<username>`
- `/creator-economy/api/subscribe/<tier_id>`
- `/creator-economy/api/mine`
- `/creator-economy/api/contracts/<id>/cancel`
- `/creator-economy/api/contracts/<id>/change-tier`

## Database
Stage 48 is additive. The new models create these tables through the application's normal `db.create_all()` development setup. For an existing production database, use Alembic/Flask-Migrate rather than relying on `create_all()`.

## Worker tasks
- `social_extreme.creator_subscription_renewals`
- `social_extreme.creator_subscription_expirations`

Configure `S48_WEBHOOK_SECRET` and place a reverse proxy/WAF in front of the webhook endpoint. Real provider adapters must additionally validate Paystack/Flutterwave-specific signatures and provider event IDs before mapping them to Stage 48 events.

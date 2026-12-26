# Social Extreme — Stage 49: Advertising Platform

Stage 49 expands the earlier Stage 29 advertising foundation into a platform-level ad system while preserving Stage 48 Creator Economy and the provider-neutral financial architecture.

## Main capabilities

- Advertiser/business onboarding
- Campaign objectives: awareness, traffic, engagement, conversion, app install, lead generation, sales
- Bid models: CPM, CPC, CPA
- Daily and lifetime campaign budgets
- Country/region/device/placement/interest targeting foundation
- Placements: feed, story, search, live, podcast, radio, marketplace, Happening
- Creative submission and moderation
- Campaign review/activation workflow
- Ad delivery endpoint
- Short-lived delivery tokens hashed at rest
- Impression/click/conversion event collection
- Billable event accounting
- Frequency-safe delivery token lifecycle
- Campaign analytics
- Funding intents with idempotency
- Reconciliation records
- Admin/moderator ad review
- Celery maintenance tasks for delivery expiry and budget guard
- Advertising navigation in the main web application

## Important financial rule

Stage 49 does not pretend to move real advertising money. Campaign funding is represented as a provider-neutral pending funding intent until a real payment provider is configured and a signed settlement webhook is received.

Do not put card PAN/CVV or raw bank credentials into Social Extreme. Use provider token/reference IDs only.

## Main routes

Web:

- `/ads/` — advertiser dashboard
- `/ads/onboard` — advertiser onboarding
- `/ads/campaign/new` — campaign creation
- `/ads/campaign/<id>` — campaign manager
- `/ads/moderation` — moderation queue

Delivery/API:

- `GET /ads/api/serve`
- `POST /ads/api/event`
- `GET /ads/api/analytics/<campaign_id>`
- `POST /ads/api/reconcile/<campaign_id>`

## Production requirements still needed

- PostgreSQL migrations (Alembic recommended)
- Real Paystack/Flutterwave/other provider integration
- Signed provider webhooks and settlement reconciliation
- Fraud/invalid-traffic detection
- Distributed frequency caps in Redis
- Real audience profile/consent signals
- Ad ranking and auction service
- Brand-safety and malware scanning for creatives
- WAF and distributed rate limiting
- Privacy/consent/legal review for targeted advertising
- Billing invoices, tax handling and advertiser statements
- High-scale event ingestion/stream processing
- Dedicated analytics warehouse

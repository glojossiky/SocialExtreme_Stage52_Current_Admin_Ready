# Stage 51 Service Boundaries

Social Extreme uses a **strangler-pattern migration**: the Flask application remains the system of record while domain capabilities are extracted behind stable APIs.

| Service | Responsibility | Data ownership target |
|---|---|---|
| identity | accounts, sessions, verification | identity DB |
| social | posts, follows, communities | social DB |
| messaging | conversations, presence | messaging DB |
| media | uploads, processing, delivery | media metadata DB + object storage |
| live | broadcasts, chat, telemetry | live DB |
| creator | creator profiles, subscriptions, content | creator DB |
| payments | payments, payouts, ledgers | financial DB |
| advertising | advertisers, campaigns, delivery, billing | advertising DB |
| marketplace | Exchange Zone | marketplace DB |
| events | Happening | events DB |
| search | indexing/query | search cluster |
| notifications | push/in-app notifications | notification DB/queue |
| analytics | events, aggregates | analytics warehouse |

Each service should eventually own its schema. Cross-service writes are replaced by APIs and events; distributed transactions are avoided in favor of idempotent commands, outbox events and compensating actions.

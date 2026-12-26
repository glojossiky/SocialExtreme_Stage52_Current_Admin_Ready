"""Stage 52 event outbox relay task."""
import json

from worker import celery
from app.event_bus_stage52 import claim_outbox, mark_published, mark_failed


@celery.task(name='social_extreme.event_bus.relay_outbox', max_retries=0)
def relay_outbox(limit=50):
    """Publish committed outbox events and persist retry/dead-letter state."""
    from app import db
    from app.service_events_stage51 import publish_event

    rows = claim_outbox(limit)
    # Release the claim transaction before calling another service/broker.
    db.session.commit()
    processed = 0
    published = 0
    for row in rows:
        try:
            event = json.loads(row['payload'])
            # publish_event expects an object exposing an envelope() method.
            class EnvelopeAdapter:
                def envelope(self):
                    return event
            result = publish_event(EnvelopeAdapter(), queue=row['queue'])
            if isinstance(result, dict) and result.get('queued') is False:
                raise RuntimeError('No event transport is configured; outbox row was not sent')
            mark_published(row['id'])
            db.session.commit()
            published += 1
        except Exception as exc:
            db.session.rollback()
            mark_failed(row, exc)
            db.session.commit()
        finally:
            processed += 1
    return {'processed': processed, 'published': published, 'failed_or_retried': processed - published}

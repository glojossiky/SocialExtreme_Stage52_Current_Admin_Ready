"""Stage 51 durable-event and command envelope helpers."""
import json, os, time, uuid
from dataclasses import dataclass, asdict

@dataclass
class ServiceEvent:
    event_type: str
    aggregate_type: str
    aggregate_id: str
    payload: dict
    producer: str
    event_id: str = ''
    occurred_at: float = 0.0
    schema_version: int = 1
    correlation_id: str = ''
    causation_id: str = ''
    def __post_init__(self):
        self.event_id = self.event_id or str(uuid.uuid4())
        self.occurred_at = self.occurred_at or time.time()
        self.correlation_id = self.correlation_id or self.event_id
    def envelope(self):
        return asdict(self)

def publish_event(event: ServiceEvent, queue=None):
    """Publish through Redis/Celery when configured; otherwise return an auditable envelope."""
    envelope = event.envelope()
    try:
        from celery import current_app
        if current_app and current_app.conf:
            target = queue or os.getenv('EVENT_QUEUE','default')
            current_app.send_task('social_extreme.events.dispatch', args=[envelope], queue=target)
            return {'queued': True, 'event': envelope}
    except Exception:
        pass
    return {'queued': False, 'event': envelope}

"""Stage 49 advertising maintenance tasks.

These tasks are safe to schedule with Celery Beat. They do not charge advertisers;
provider settlement remains outside the worker and must arrive through verified webhooks.
"""
from worker import celery
from . import db
from .models import AdCampaign, AdDelivery, now

@celery.task(name='social_extreme.advertising_expire_deliveries')
def expire_ad_deliveries(limit=1000):
    rows=AdDelivery.query.filter(AdDelivery.expires_at < now()).limit(limit).all()
    ids=[]
    for row in rows:
        ids.append(row.id)
        db.session.delete(row)
    db.session.commit()
    return {'expired':len(ids),'ids':ids}

@celery.task(name='social_extreme.advertising_budget_guard')
def advertising_budget_guard(limit=1000):
    rows=AdCampaign.query.filter(AdCampaign.status=='active').limit(limit).all()
    paused=[]
    for c in rows:
        if c.total_budget_minor and c.spent_minor >= c.total_budget_minor:
            c.status='exhausted'; paused.append(c.id)
    db.session.commit()
    return {'exhausted_campaigns':paused}

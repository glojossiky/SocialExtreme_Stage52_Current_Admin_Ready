"""Stage 48 recurring creator-economy worker tasks.

Production deployments should run these tasks from Celery Beat or another durable
scheduler. They never charge a card directly; payment-provider adapters own the
actual charge and return signed webhooks to the Flask control plane.
"""
from worker import celery
from .creator_economy_stage48 import process_due_renewals, process_expired_contracts

@celery.task(name='social_extreme.creator_subscription_renewals')
def creator_subscription_renewals(limit=100):
    return {'ok':True,'contract_ids':process_due_renewals(limit)}

@celery.task(name='social_extreme.creator_subscription_expirations')
def creator_subscription_expirations(limit=100):
    return {'ok':True,'contract_ids':process_expired_contracts(limit)}

"""
HMAC-SHA256 signed webhook delivery engine.

Callers:
    from apps.webhooks.engine import dispatch_webhook
    dispatch_webhook(institution, 'session.flagged', payload)

The webhook_secret is stored on Institution.webhook_secret.
Each delivery is signed: X-Proctoring-Signature: sha256=<hmac>
"""
import hashlib
import hmac
import json
import logging
from datetime import datetime

from celery import shared_task

logger = logging.getLogger(__name__)

MAX_RETRIES = 5
RETRY_BACKOFF = 60  # seconds


def dispatch_webhook(institution, event_type: str, payload: dict):
    """
    Enqueue a webhook delivery task.
    No-ops if the institution has no webhook_url configured.
    """
    if not institution.webhook_url:
        return
    deliver_webhook.apply_async(
        kwargs={
            'institution_id': str(institution.id),
            'event_type': event_type,
            'payload': payload,
        },
        queue='notifications',
    )


@shared_task(
    bind=True,
    queue='notifications',
    name='webhooks.deliver_webhook',
    max_retries=MAX_RETRIES,
    default_retry_delay=RETRY_BACKOFF,
)
def deliver_webhook(self, institution_id: str, event_type: str, payload: dict):
    import requests
    from apps.accounts.models import Institution

    try:
        institution = Institution.objects.get(id=institution_id, is_active=True)
    except Institution.DoesNotExist:
        return

    if not institution.webhook_url:
        return

    body = json.dumps({
        'event': event_type,
        'institution_id': institution_id,
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'data': payload,
    }, separators=(',', ':'))

    signature = _sign(body, institution.webhook_secret)

    try:
        response = requests.post(
            institution.webhook_url,
            data=body,
            headers={
                'Content-Type': 'application/json',
                'X-Proctoring-Signature': f'sha256={signature}',
                'X-Proctoring-Event': event_type,
            },
            timeout=10,
        )
        response.raise_for_status()
        logger.info('Webhook delivered: inst=%s event=%s status=%s',
                    institution_id, event_type, response.status_code)
    except Exception as exc:
        logger.warning('Webhook delivery failed (attempt %d): %s', self.request.retries + 1, exc)
        raise self.retry(exc=exc, countdown=RETRY_BACKOFF * (2 ** self.request.retries))


def _sign(body: str, secret: str) -> str:
    return hmac.new(
        secret.encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()

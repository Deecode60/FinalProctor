import os
import logging

from celery import Celery
from celery.signals import worker_ready

logger = logging.getLogger(__name__)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.development')

app = Celery('proctoring')

app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()


@worker_ready.connect
def preload_ai_models(sender, **kwargs):
    """Download and cache YOLO + MediaPipe once at worker startup, not inside tasks."""
    try:
        from apps.detection.tasks import _get_yolo, _get_holistic
        logger.warning('Preloading YOLO model...')
        _get_yolo()
        logger.warning('Preloading MediaPipe Holistic...')
        _get_holistic()
        logger.warning('AI models ready.')
    except Exception as exc:
        logger.error('AI model preload failed: %s', exc)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')

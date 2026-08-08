import logging

from celery import shared_task
from django.db import models, transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

BROWSER_EVENT_TYPES = frozenset({
    'tab_hidden',
    'focus_lost',
    'fullscreen_exit',
    'copy_attempt',
    'paste_attempt',
    'right_click',
    'devtools_open',
    'keyboard_shortcut',
})


@shared_task(
    queue='notifications',
    name='sessions.log_browser_event',
    max_retries=3,
    default_retry_delay=5,
)
def log_browser_event(session_id: str, event_name: str):
    from apps.sessions.models import EventLog, FlaggedEvent, ProctoringSession
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer

    if event_name not in BROWSER_EVENT_TYPES:
        logger.warning('Unknown browser event: %s', event_name)
        return

    try:
        session = ProctoringSession.objects.get(
            id=session_id,
            status=ProctoringSession.Status.ACTIVE,
        )
    except ProctoringSession.DoesNotExist:
        return

    try:
        with transaction.atomic():
            log = EventLog.objects.create(
                session=session,
                event_type=event_name,
                confidence_score=1.0,
                raw_metadata={'source': 'browser'},
            )
            FlaggedEvent.objects.create(log=log)
            ProctoringSession.objects.filter(pk=session.pk).update(
                total_flags=models.F('total_flags') + 1
            )
    except Exception as exc:
        logger.error('Browser event flag persist error session=%s event=%s: %s', session_id, event_name, exc)
        return

    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            f'proctors_{session.institution_id}',
            {
                'type': 'new_flag',
                'session_id': str(session_id),
                'flag_type': event_name,
                'confidence': 1.0,
                'flag_id': str(log.flag.id),
                'student_name': session.lms_student_name,
                'exam_name': session.lms_exam_name,
                'timestamp': timezone.now().isoformat(),
            },
        )
    except Exception as exc:
        logger.error('Browser event channel broadcast error session=%s: %s', session_id, exc)


@shared_task(
    queue='notifications',
    name='sessions.take_periodic_snapshot',
)
def take_periodic_snapshot(session_id: str, image_b64: str):
    """Saves a periodic (non-flag) snapshot for session timeline view."""
    import base64
    import uuid
    from pathlib import Path

    from django.conf import settings
    from apps.sessions.models import PeriodicSnapshot, ProctoringSession

    try:
        session = ProctoringSession.objects.get(
            id=session_id,
            status=ProctoringSession.Status.ACTIVE,
        )
    except ProctoringSession.DoesNotExist:
        return

    try:
        raw = base64.b64decode(image_b64)
    except Exception:
        return

    snapshot_dir = Path(settings.MEDIA_ROOT) / 'snapshots' / str(session_id)
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    filename = f'{uuid.uuid4().hex}.jpg'
    path = snapshot_dir / filename
    path.write_bytes(raw)

    rel_path = f'snapshots/{session_id}/{filename}'
    PeriodicSnapshot.objects.create(session=session, image_path=rel_path)


@shared_task(
    queue='notifications',
    name='sessions.save_flag_snippet',
)
def save_flag_snippet(session_id: str, video_b64: str):
    """Saves a 10 s video snippet attached to the most recent pending flag for this session."""
    import base64
    import uuid
    from pathlib import Path

    from django.conf import settings
    from apps.sessions.models import FlaggedEvent, ProctoringSession

    try:
        ProctoringSession.objects.get(id=session_id)
    except ProctoringSession.DoesNotExist:
        return

    try:
        raw = base64.b64decode(video_b64)
    except Exception:
        return

    snippet_dir = Path(settings.MEDIA_ROOT) / 'snippets' / str(session_id)
    snippet_dir.mkdir(parents=True, exist_ok=True)

    filename = f'{uuid.uuid4().hex}.webm'
    path = snippet_dir / filename
    path.write_bytes(raw)

    rel_path = f'snippets/{session_id}/{filename}'

    # Attach to the most recent pending flag for this session.
    # WAV audio evidence must not be overwritten — it is the only proof for
    # audio_detected flags. JPEG snapshots CAN be overwritten by this better video clip.
    flag = (
        FlaggedEvent.objects
        .filter(log__session_id=session_id, status=FlaggedEvent.Status.PENDING)
        .exclude(video_snippet_path__endswith='.wav')
        .order_by('-flagged_at')
        .first()
    )
    if flag:
        flag.video_snippet_path = rel_path
        flag.save(update_fields=['video_snippet_path'])

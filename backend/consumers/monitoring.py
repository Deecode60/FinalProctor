import base64
import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from apps.detection.tasks import process_video_frame, process_audio_chunk
from apps.sessions.models import ProctoringSession

logger = logging.getLogger(__name__)


class MonitoringConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for the student's monitoring interface.

    Receives:
        { "type": "video_frame",  "data": "<base64 JPEG>" }
        { "type": "audio_chunk",  "data": "<base64 PCM>" }
        { "type": "browser_event","event": "tab_hidden|focus_lost|fullscreen_exit" }
        { "type": "ping" }

    Sends:
        { "type": "calibrating", "remaining": <int> }
        { "type": "flag",        "flag_type": "...", "confidence": 0.87 }
        { "type": "pong" }
    """

    async def connect(self):
        self.session_id = self.scope['url_route']['kwargs']['session_id']
        self.user = self.scope['user']

        if self.user.is_anonymous:
            logger.warning('WS CONNECT REJECTED — anonymous user session=%s', self.session_id)
            await self.close(code=4001)
            return

        session = await self._get_session()
        if session is None:
            logger.warning('WS CONNECT REJECTED — session not found or not ACTIVE session=%s', self.session_id)
            await self.close(code=4004)
            return

        self.session = session
        self.room_group = f'session_{self.session_id}'

        await self.channel_layer.group_add(self.room_group, self.channel_name)
        await self.accept()
        logger.warning('WS CONNECTED OK session=%s user=%s', self.session_id, type(self.user).__name__)

    async def disconnect(self, close_code):
        if hasattr(self, 'room_group'):
            await self.channel_layer.group_discard(self.room_group, self.channel_name)
        logger.info('MonitoringConsumer disconnected: session=%s code=%s',
                    getattr(self, 'session_id', '?'), close_code)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            payload = json.loads(text_data or '{}')
        except json.JSONDecodeError:
            return

        msg_type = payload.get('type')

        if msg_type == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

        elif msg_type == 'video_frame':
            logger.warning('WS RX video_frame session=%s size=%d', self.session_id, len(payload.get('data', '')))
            process_video_frame.delay(
                session_id=str(self.session_id),
                frame_b64=payload.get('data', ''),
            )

        elif msg_type == 'audio_chunk':
            process_audio_chunk.delay(
                session_id=str(self.session_id),
                audio_b64=payload.get('data', ''),
            )

        elif msg_type == 'periodic_snapshot':
            from apps.sessions.tasks import take_periodic_snapshot
            take_periodic_snapshot.delay(
                session_id=str(self.session_id),
                image_b64=payload.get('data', ''),
            )

        elif msg_type == 'flag_snippet':
            from apps.sessions.tasks import save_flag_snippet
            save_flag_snippet.delay(
                session_id=str(self.session_id),
                video_b64=payload.get('data', ''),
            )

        elif msg_type == 'browser_event':
            logger.warning('WS RX browser_event=%s session=%s', payload.get('event', ''), self.session_id)
            from apps.sessions.tasks import log_browser_event
            log_browser_event.delay(
                session_id=str(self.session_id),
                event_name=payload.get('event', ''),
            )

    # ── Group message handlers (called by Celery via channel layer) ───────────

    async def session_flag(self, event):
        """Forward flag notification to the student browser."""
        await self.send(text_data=json.dumps({
            'type': 'flag',
            'flag_type': event['flag_type'],
            'confidence': event.get('confidence'),
        }))

    async def calibration_status(self, event):
        await self.send(text_data=json.dumps({
            'type': 'calibrating',
            'remaining': event['remaining'],
        }))

    # ── DB helpers ────────────────────────────────────────────────────────────

    @database_sync_to_async
    def _get_session(self):
        from consumers.middleware import SessionStudent
        try:
            qs = ProctoringSession.objects.select_related('institution')
            # SessionStudent (LTI student) is already bound to this session via their
            # signed session JWT — no additional institution check needed.
            # Real users (proctors/admins) must belong to the session's institution.
            if not isinstance(self.user, SessionStudent):
                qs = qs.filter(institution_id=self.user.institution_id)
            return qs.get(
                id=self.session_id,
                status=ProctoringSession.Status.ACTIVE,
            )
        except ProctoringSession.DoesNotExist:
            return None

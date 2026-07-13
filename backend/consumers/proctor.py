import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

logger = logging.getLogger(__name__)

PROCTOR_BROADCAST_GROUP = 'proctors_{institution_id}'


class ProctorConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for the proctor dashboard.

    Receives:
        { "type": "ping" }

    Sends:
        { "type": "new_flag",    "session_id": "...", "flag_type": "...",
          "confidence": 0.87,    "student_name": "...", "exam_name": "...",
          "flag_id": "...",      "timestamp": "..." }
        { "type": "session_risk_update", "session_id": "...", "risk_score": "high" }
        { "type": "pong" }
    """

    async def connect(self):
        self.user = self.scope['user']

        if self.user.is_anonymous or not self.user.is_proctor:
            await self.close(code=4001)
            return

        self.institution_id = str(self.user.institution_id)
        self.group_name = f'proctors_{self.institution_id}'

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._mark_online(True)
        logger.info('ProctorConsumer connected: user=%s', self.user.id)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)
        await self._mark_online(False)
        logger.info('ProctorConsumer disconnected: user=%s', self.user.id)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            payload = json.loads(text_data or '{}')
        except json.JSONDecodeError:
            return

        if payload.get('type') == 'ping':
            await self.send(text_data=json.dumps({'type': 'pong'}))

    # ── Group message handlers ─────────────────────────────────────────────────

    async def new_flag(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_flag',
            **{k: v for k, v in event.items() if k != 'type'},
        }))

    async def session_risk_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'session_risk_update',
            'session_id': event['session_id'],
            'risk_score': event['risk_score'],
        }))

    # ── Helpers ───────────────────────────────────────────────────────────────

    @database_sync_to_async
    def _mark_online(self, online: bool):
        pass

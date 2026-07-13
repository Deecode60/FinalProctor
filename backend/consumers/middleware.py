from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken


class SessionStudent:
    """
    Synthetic user object for a student who authenticated via LTI session token.
    Not a real Django User — just carries the session_id so the monitoring
    consumer knows which session to attach to.
    """
    is_anonymous = False
    is_authenticated = True
    is_superuser = False
    is_staff = False
    is_active = True

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.id = None
        self.institution_id = None

    @property
    def is_admin(self):
        return False

    @property
    def is_proctor(self):
        return False


@database_sync_to_async
def get_user_from_token(token_key: str):
    from apps.accounts.models import User
    try:
        token = AccessToken(token_key)
        return User.objects.select_related('institution', 'department').get(
            id=token['user_id'], is_active=True
        )
    except (InvalidToken, TokenError, User.DoesNotExist):
        return None


def _decode_session_token(token_key: str):
    """Returns session_id string if valid session JWT, else None."""
    try:
        import jwt as pyjwt
        from django.conf import settings
        payload = pyjwt.decode(token_key, settings.SECRET_KEY, algorithms=['HS256'])
        if payload.get('token_type') == 'session' and payload.get('session_id'):
            return payload['session_id']
    except Exception:
        pass
    return None


class JWTAuthMiddleware(BaseMiddleware):
    """
    Authenticates WebSocket connections via a JWT passed as ?token= query param.

    Supports two token types:
    - User JWT (issued by simplejwt login): populates scope['user'] with a real User
    - Session JWT (issued by LTI launch):   populates scope['user'] with SessionStudent
    """

    async def __call__(self, scope, receive, send):
        query_string = scope.get('query_string', b'').decode()
        params = parse_qs(query_string)
        token_list = params.get('token', [])

        if token_list:
            token_key = token_list[0]

            session_id = _decode_session_token(token_key)
            if session_id:
                scope['user'] = SessionStudent(session_id=session_id)
            else:
                user = await get_user_from_token(token_key)
                scope['user'] = user if user is not None else AnonymousUser()
        else:
            scope['user'] = AnonymousUser()

        return await super().__call__(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    return JWTAuthMiddleware(inner)

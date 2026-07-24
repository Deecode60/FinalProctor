import logging

import redis as _redis
from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)

_redis_client = None


def _get_redis():
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = _redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=1,
                decode_responses=True,
            )
        except Exception:
            pass
    return _redis_client


def _activity_key(user_id):
    return f"inactivity:{user_id}"


def touch_activity(user_id: int) -> None:
    timeout = getattr(settings, 'INACTIVITY_TIMEOUT', 0)
    if not timeout:
        return
    try:
        r = _get_redis()
        if r:
            r.set(_activity_key(user_id), "1", ex=timeout)
    except Exception as exc:
        logger.warning("Activity touch failed for user %s: %s", user_id, exc)


def check_activity(user_id: int) -> bool:
    timeout = getattr(settings, 'INACTIVITY_TIMEOUT', 0)
    if not timeout:
        return True  # Tracking disabled (local dev)
    try:
        r = _get_redis()
        if r is None:
            return True  # Redis unavailable — fail open, don't lock users out
        return bool(r.exists(_activity_key(user_id)))
    except Exception as exc:
        logger.warning("Activity check failed for user %s: %s", user_id, exc)
        return True  # Fail open


def delete_activity(user_id: int) -> None:
    try:
        r = _get_redis()
        if r:
            r.delete(_activity_key(user_id))
    except Exception as exc:
        logger.warning("Activity delete failed for user %s: %s", user_id, exc)


class CookieJWTAuthentication(JWTAuthentication):
    """
    Reads the JWT from the HttpOnly 'access_token' cookie first.
    Falls back to Authorization: Bearer <token> so Postman / mobile clients work.
    On every authenticated request the inactivity window is reset in Redis.
    """

    def authenticate(self, request):
        cookie_token = request.COOKIES.get('access_token')
        if cookie_token:
            try:
                validated = self.get_validated_token(cookie_token)
                user = self.get_user(validated)
                self._enforce_verified(user)
                self._enforce_activity(user.id)
                touch_activity(user.id)
                return user, validated
            except (InvalidToken, TokenError):
                pass

        result = super().authenticate(request)
        if result is not None:
            user, validated = result
            self._enforce_verified(user)
            self._enforce_activity(user.id)
            touch_activity(user.id)
        return result

    @staticmethod
    def _enforce_verified(user) -> None:
        if not user.email_verified:
            raise AuthenticationFailed(
                'Your email address has not been verified.',
                code='email_not_verified',
            )

    @staticmethod
    def _enforce_activity(user_id: int) -> None:
        if not check_activity(user_id):
            raise AuthenticationFailed(
                'Your session has expired due to inactivity. Please log in again.',
                code='session_expired',
            )

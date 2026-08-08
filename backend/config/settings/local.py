import os

os.environ.setdefault('SECRET_KEY', 'local-dev-key-not-for-production')
# Must be set before base.py loads so os.environ.get('REDIS_URL') picks it up
os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/0')

from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS = ['*']

# ── SQLite — no PostgreSQL or Docker needed ───────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ── Redis channel layer — required so Celery tasks can push flags to consumers ─
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {'hosts': ['redis://localhost:6379/0']},
    }
}

CELERY_BROKER_URL = 'redis://localhost:6379/0'

# ── Email — Gmail SMTP ────────────────────────────────────────────────────────
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'finalproctor@gmail.com'
EMAIL_HOST_PASSWORD = 'ryulwsyikjdihoaw'
DEFAULT_FROM_EMAIL = 'FinalProctor <finalproctor@gmail.com>'

CORS_ALLOW_ALL_ORIGINS = True

INACTIVITY_TIMEOUT = 0

# Short token lifetimes for local testing — revert before going live
from datetime import timedelta
SIMPLE_JWT = {
    **SIMPLE_JWT,
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(minutes=60*72),  # 3 days
}

INSTALLED_APPS = [app for app in INSTALLED_APPS if app != 'debug_toolbar']
MIDDLEWARE = [mw for mw in MIDDLEWARE if 'debug_toolbar' not in mw]

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
}

# ── Session cookies — must be SameSite=None for LTI 1.3 cross-site POST ──────
SESSION_COOKIE_SAMESITE = 'None'
SESSION_COOKIE_SECURE = True   # required by browsers when SameSite=None

# ── LTI 1.3 ──────────────────────────────────────────────────────────────────
LTI_PRIVATE_KEY_PATH = str(BASE_DIR / 'lti_keys' / 'private.pem')
LTI_PUBLIC_KEY_PATH  = str(BASE_DIR / 'lti_keys' / 'public.pem')
LTI_DEPLOYMENT_IDS   = ['1']
# Set this to your ngrok HTTPS URL when testing LTI (no trailing slash)
# e.g. FRONTEND_URL = 'http://localhost:3000'
FRONTEND_URL = 'http://localhost:3000'

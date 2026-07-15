import os

os.environ.setdefault('SECRET_KEY', 'local-dev-key-not-for-production')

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

# ── In-memory channel layer — no Redis needed ─────────────────────────────────
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    }
}

# ── Celery runs synchronously — no worker process needed ─────────────────────
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# ── Emails print to console ───────────────────────────────────────────────────
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

CORS_ALLOW_ALL_ORIGINS = True

# Redis running in WSL2 — enable inactivity tracking for local testing
REDIS_URL = 'redis://localhost:6379/0'
INACTIVITY_TIMEOUT = 60  # 1 minute for Postman testing (set to 600 for production)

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

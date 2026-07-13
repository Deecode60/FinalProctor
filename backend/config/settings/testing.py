import os

# Must be set before importing base.py which reads it via os.environ['SECRET_KEY']
os.environ.setdefault('SECRET_KEY', 'django-insecure-test-key-only-for-ci-never-use-in-production')
os.environ.setdefault('ALLOWED_HOSTS', '*')

from .base import *  # noqa: E402, F401, F403

DEBUG = False
ALLOWED_HOSTS = ['*']

# ── In-memory SQLite — no Docker dependency ───────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# ── In-memory channel layer — no Redis dependency ────────────────────────────
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    }
}

# ── Celery runs synchronously in the same process ────────────────────────────
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# ── Emails captured in memory for assertion ───────────────────────────────────
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

# ── Strip any dev-only apps that require extra services ───────────────────────
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != 'debug_toolbar']
MIDDLEWARE = [mw for mw in MIDDLEWARE if 'debug_toolbar' not in mw]

# ── Fast password hashing so test suite doesn't crawl ────────────────────────
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# ── Dummy Redis URL (tests don't hit Redis directly) ─────────────────────────
REDIS_URL = 'redis://localhost:6379/0'

from .base import *  # noqa: F401, F403

DEBUG = True

ALLOWED_HOSTS = ['*']

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', 'proctoring'),
        'USER': os.environ.get('POSTGRES_USER', 'proctoring_user'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', 'proctoring_pass'),
        'HOST': os.environ.get('POSTGRES_HOST', 'postgres'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {'connect_timeout': 10},
    }
}

CORS_ALLOW_ALL_ORIGINS = True

# SMTP credentials come from .env — base.py already configures smtp.gmail.com
# No console override here so real emails are sent during development

INSTALLED_APPS += ['debug_toolbar']  # noqa: F405
MIDDLEWARE.insert(1, 'debug_toolbar.middleware.DebugToolbarMiddleware')  # noqa: F405
INTERNAL_IPS = ['127.0.0.1']

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {'class': 'logging.StreamHandler'},
    },
    'root': {'handlers': ['console'], 'level': 'DEBUG'},
    'loggers': {
        'django': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'celery': {'handlers': ['console'], 'level': 'DEBUG', 'propagate': False},
        'apps':   {'handlers': ['console'], 'level': 'DEBUG', 'propagate': False},
    },
}

import os
from datetime import timedelta
from pathlib import Path

from django.urls import reverse_lazy

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ['SECRET_KEY']

ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '').split(',')

DJANGO_APPS = [
    'unfold',
    'unfold.contrib.filters',
    'unfold.contrib.forms',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'channels',
    'django_celery_beat',
    'django_celery_results',
    'anymail',
]

LOCAL_APPS = [
    'apps.accounts',
    'apps.institutions',
    'apps.exams',
    'apps.sessions',
    'apps.detection',
    'apps.lti',
    'apps.webhooks',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# ── Custom user model ─────────────────────────────────────────────────────────
AUTH_USER_MODEL = 'accounts.User'

# ── Password validation ───────────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = []  # Validation handled by RegisterUserSerializer._validate_password_strength

# ── Internationalisation ──────────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ── Static / Media ────────────────────────────────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Django REST Framework ─────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'apps.accounts.authentication.CookieJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'EXCEPTION_HANDLER': 'config.exceptions.custom_exception_handler',
}

# ── JWT ───────────────────────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=8),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': False,
    'ALGORITHM': 'HS256',
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# ── Django Channels ───────────────────────────────────────────────────────────
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            'hosts': [os.environ.get('REDIS_URL', 'redis://redis:6379/0')],
            'capacity': 1500,
            'expiry': 10,
        },
    },
}

# ── Celery ────────────────────────────────────────────────────────────────────
CELERY_BROKER_URL = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
CELERY_RESULT_BACKEND = 'django-db'
CELERY_CACHE_BACKEND = 'django-cache'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300        # 5 minutes hard limit per task
CELERY_TASK_SOFT_TIME_LIMIT = 240   # 4 minutes soft limit
CELERY_WORKER_MAX_TASKS_PER_CHILD = 100

CELERY_TASK_ROUTES = {
    'apps.detection.tasks.*':   {'queue': 'detection'},
    'apps.webhooks.tasks.*':    {'queue': 'notifications'},
    'apps.accounts.tasks.*':    {'queue': 'notifications'},
}

CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# ── Email ─────────────────────────────────────────────────────────────────────
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True') == 'True'
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'AI Proctoring <noreply@proctoring.app>')

# ── Redis ─────────────────────────────────────────────────────────────────────
REDIS_URL = os.environ.get('REDIS_URL', 'redis://redis:6379/0')

# ── LTI ───────────────────────────────────────────────────────────────────────
LTI_PRIVATE_KEY_PATH = os.environ.get('LTI_PRIVATE_KEY_PATH', '')
LTI_PUBLIC_KEY_PATH = os.environ.get('LTI_PUBLIC_KEY_PATH', '')
LTI_DEPLOYMENT_IDS = os.environ.get('LTI_DEPLOYMENT_IDS', '1').split(',')
SESSION_TOKEN_LIFETIME_HRS = int(os.environ.get('SESSION_TOKEN_LIFETIME_HRS', 12))

# ── AI Engine ─────────────────────────────────────────────────────────────────
YOLO_MODEL_PATH = os.environ.get('YOLO_MODEL_PATH', 'ai_engine/weights/yolov8n.pt')

# ── Application settings ──────────────────────────────────────────────────────
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000')

# Force re-login after 10 minutes of no API activity (backend-enforced, stored in Redis)
INACTIVITY_TIMEOUT = int(os.environ.get('INACTIVITY_TIMEOUT', 600))

# Video snippet: 5s pre-flag + 5s post-flag (FR-52)
SNIPPET_PRE_SECONDS = 5
SNIPPET_POST_SECONDS = 5

# Periodic snapshot interval in seconds (FR-44)
SNAPSHOT_INTERVAL_SECONDS = 45

# Default flag review deadline in hours (FR-69)
DEFAULT_REVIEW_DEADLINE_HRS = 48

# Minimum / maximum retention days (FR-82)
MIN_RETENTION_DAYS = 30
MAX_RETENTION_DAYS = 730

# ── Admin UI (django-unfold) ──────────────────────────────────────────────────
UNFOLD = {
    "SITE_TITLE": "FinalProctor",
    "SITE_HEADER": "FinalProctor",
    "SITE_URL": "/",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": False,
    "COLORS": {
        "primary": {
            "50":  "240 249 255",
            "100": "224 242 254",
            "200": "186 230 253",
            "300": "125 211 252",
            "400": "56  189 248",
            "500": "14  165 233",
            "600": "2   132 199",
            "700": "3   105 161",
            "800": "7   89  133",
            "900": "12  74  110",
            "950": "8   47  73",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Accounts",
                "separator": True,
                "collapsible": False,
                "items": [
                    {
                        "title": "Institutions",
                        "icon": "business",
                        "link": reverse_lazy("admin:accounts_institution_changelist"),
                    },
                    {
                        "title": "Users",
                        "icon": "group",
                        "link": reverse_lazy("admin:accounts_user_changelist"),
                    },
                ],
            },
            {
                "title": "Academic Structure",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Academic Sessions",
                        "icon": "calendar_today",
                        "link": reverse_lazy("admin:institutions_academicsession_changelist"),
                    },
                    {
                        "title": "Faculties",
                        "icon": "school",
                        "link": reverse_lazy("admin:institutions_faculty_changelist"),
                    },
                    {
                        "title": "Departments",
                        "icon": "apartment",
                        "link": reverse_lazy("admin:institutions_department_changelist"),
                    },
                    {
                        "title": "Courses",
                        "icon": "menu_book",
                        "link": reverse_lazy("admin:institutions_course_changelist"),
                    },
                ],
            },
            {
                "title": "Exams",
                "separator": True,
                "collapsible": False,
                "items": [
                    {
                        "title": "Exam Records",
                        "icon": "quiz",
                        "link": reverse_lazy("admin:exams_examrecord_changelist"),
                    },
                    {
                        "title": "Proctor Assignments",
                        "icon": "assignment_ind",
                        "link": reverse_lazy("admin:exams_examproctor_changelist"),
                    },
                ],
            },
            {
                "title": "Proctoring",
                "separator": True,
                "collapsible": False,
                "items": [
                    {
                        "title": "Sessions",
                        "icon": "videocam",
                        "link": reverse_lazy("admin:proctoring_sessions_proctoringsession_changelist"),
                    },
                    {
                        "title": "Flagged Events",
                        "icon": "flag",
                        "link": reverse_lazy("admin:proctoring_sessions_flaggedevent_changelist"),
                    },
                ],
            },
        ],
    },
}

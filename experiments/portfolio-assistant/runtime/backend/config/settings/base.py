"""Base settings shared by all environments. Values come from the environment (.env)."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, []),
    FMP_RATE_LIMIT_PER_MINUTE=(int, 300),
)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

# --- Applications -----------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
THIRD_PARTY_APPS = [
    "rest_framework",
    "django_filters",
    "corsheaders",
    "storages",
    "django_celery_beat",
    "django_celery_results",
    "drf_spectacular",
]
LOCAL_APPS = [
    "core",
    "apps.users",
    "apps.market",
    "apps.analysis",
    "apps.portfolios",
    "apps.assistant",
    "apps.research",
    "apps.ingest",
]
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database / cache -------------------------------------------------------
DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_URL"),
    }
}

AUTH_USER_MODEL = "users.User"

# --- I18N ---------------------------------------------------------------------
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("uk", "Українська")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- Static / media (S3 via MinIO locally) ----------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME")
AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL")
AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="us-east-1")
AWS_S3_ADDRESSING_STYLE = "path"
AWS_DEFAULT_ACL = None
STORAGES = {
    "default": {"BACKEND": "storages.backends.s3.S3Storage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# --- DRF / auth ----------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
        "core.permissions.DemoReadOnly",
    ],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.DefaultPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {
        "assistant_confirm": env("ASSISTANT_CONFIRM_RATE", default="10/hour"),
    },
}
SPECTACULAR_SETTINGS = {
    "TITLE": "FinRadar API",
    "DESCRIPTION": "Human-centred robo-advisor with a one-stage LLM filing pipeline.",
    "VERSION": "0.1.0",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
}

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_EXPOSE_HEADERS = ["X-Total-Count", "X-Sofia-Remaining-Week", "Retry-After"]

# --- Celery -------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND")
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 60 * 30
CELERY_TASK_SOFT_TIME_LIMIT = 60 * 25
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
# Bulk ingest (downloads, LLM runs) never blocks user-facing computations (proposals).
CELERY_TASK_DEFAULT_QUEUE = "default"
CELERY_TASK_ROUTES = {
    "assistant.finish_action": {"queue": "default"},
    "portfolios.demo_deposit": {"queue": "default"},
    "portfolios.demo_rebalance": {"queue": "default"},
    "market.sync_instrument_list": {"queue": "ingest"},
    "market.sync_universe": {"queue": "ingest"},
    "market.sync_prices": {"queue": "ingest"},
    "market.sync_fundamentals": {"queue": "ingest"},
    "market.sync_instrument_profile": {"queue": "ingest"},
    "market.discover_filings": {"queue": "ingest"},
    "market.sync_calendar": {"queue": "ingest"},
    "market.download_filing": {"queue": "ingest"},
    "market.sync_market_hours": {"queue": "default"},
    "market.sync_exchange_holidays": {"queue": "ingest"},
    "market.sync_quotes": {"queue": "ingest"},
    "market.sync_macro": {"queue": "ingest"},
    "market.sync_calendar_feeds": {"queue": "ingest"},
    "market.universe_hygiene": {"queue": "ingest"},
    "market.sync_company_data": {"queue": "ingest"},
    "market.sync_company_data_all": {"queue": "ingest"},
    "market.sync_news_latest": {"queue": "ingest"},
    "market.prune_news": {"queue": "ingest"},
    "analysis.generate_view_for_filing": {"queue": "ingest"},
    "analysis.backfill_views": {"queue": "ingest"},
    "ingest.run_backfill": {"queue": "ingest"},
    "ingest.run_backfill_step": {"queue": "ingest"},
}

# --- External services (server-side only) ------------------------------------
FMP_API_KEY = env("FMP_API_KEY", default="")
FMP_BASE_URL = env("FMP_BASE_URL", default="https://financialmodelingprep.com/stable")
FMP_RATE_LIMIT_PER_MINUTE = env("FMP_RATE_LIMIT_PER_MINUTE")
OPENROUTER_API_KEY = env("OPENROUTER_API_KEY", default="")
OPENROUTER_BASE_URL = env("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")
LLM_PIPELINE_MODEL = env("LLM_PIPELINE_MODEL", default="google/gemini-2.5-flash")
LLM_ASSISTANT_MODEL = env("LLM_ASSISTANT_MODEL", default="openai/gpt-6-luna")
LLM_ASSISTANT_FALLBACK_MODEL = env("LLM_ASSISTANT_FALLBACK_MODEL", default="z-ai/glm-5.3-flash")
LLM_ASSISTANT_TOOLS_ENABLED = env.bool("LLM_ASSISTANT_TOOLS_ENABLED", default=True)
LLM_ASSISTANT_MAX_STEPS = env.int("LLM_ASSISTANT_MAX_STEPS", default=4)
# Read-only recalculation of a saved proposal with changed limits, cash or filing signals.
LLM_ASSISTANT_WHAT_IF_ENABLED = env.bool("LLM_ASSISTANT_WHAT_IF_ENABLED", default=True)
# After a recalculation, hold back an explanation whose numbers the tool results do not contain.
LLM_ASSISTANT_NUMBER_CHECK_ENABLED = env.bool("LLM_ASSISTANT_NUMBER_CHECK_ENABLED", default=True)
# "scoped": amounts reach the model only through the tools that need them (overview, ledger,
# price, operations); "percent_only": no money at all, ledger actions become links.
ASSISTANT_MONEY_SCOPE = env("ASSISTANT_MONEY_SCOPE", default="scoped")
# Sofia request quota per user: burst per minute and a weekly budget (LLM cost guard).
ASSISTANT_RATE_PER_MINUTE = env.int("ASSISTANT_RATE_PER_MINUTE", default=5)
ASSISTANT_RATE_PER_WEEK = env.int("ASSISTANT_RATE_PER_WEEK", default=100)
RESEARCH_DATA_DIR = Path("/research-data")
# Accounts are issued by the author on request during the research phase; self-registration
# stays available for local development and tests only.
USERS_SELF_REGISTRATION = env.bool("USERS_SELF_REGISTRATION", default=False)
# The shared read-only demo account every "Try the demo" visitor signs into; its portfolio
# lives on its own (portfolios.demo_deposit / demo_rebalance in the beat schedule).
DEMO_ACCOUNT_EMAIL = env("DEMO_ACCOUNT_EMAIL", default="demo@finradar.local")

# --- Logging (never log secrets; see core.logging_filters) -------------------
# Console always (Docker captures it). In production LOG_DIR names a bind-mounted directory
# and every process additionally appends to <LOG_DIR>/<LOG_NAME>.log; rotation is done by
# logrotate on the host (WatchedFileHandler reopens the file), so gunicorn workers and
# Celery child processes can share one file safely.
LOG_DIR = env("LOG_DIR", default="")
LOG_NAME = env("LOG_NAME", default="backend")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"redact_secrets": {"()": "core.logging_filters.RedactSecretsFilter"}},
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
            "filters": ["redact_secrets"],
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"level": "INFO"},
        "apps": {"level": "DEBUG" if DEBUG else "INFO"},
        "finradar_core": {"level": "INFO"},
    },
}
if LOG_DIR:
    LOGGING["handlers"]["file"] = {
        "class": "logging.handlers.WatchedFileHandler",
        "filename": str(Path(LOG_DIR) / f"{LOG_NAME}.log"),
        "formatter": "standard",
        "filters": ["redact_secrets"],
    }
    LOGGING["root"]["handlers"].append("file")
# keep the handlers above: Celery must not replace the root logger's configuration
CELERY_WORKER_HIJACK_ROOT_LOGGER = False

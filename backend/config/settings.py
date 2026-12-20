"""Einstellungen. Alles, was sich je Installation unterscheidet, kommt aus Umgebungsvariablen."""

import os
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def env_required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"Die Umgebungsvariable {name} fehlt.")
    return value


SECRET_KEY = env_required("SECRET_KEY")
DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Betriebsart: Demo mit einem Arbeitsbereich je Besucher oder Kundenbetrieb mit festen Benutzern.
DEMO_MODE = env_bool("DEMO_MODE", False)
DEMO_LIFETIME_HOURS = 24
DEMO_MAX_WORKSPACES = int(os.environ.get("DEMO_MAX_WORKSPACES", "500"))

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "drf_spectacular",
    "procrastinate.contrib.django",
    "workspaces",
    "audit",
    "invoices",
    "demo",
    "approvals",
    "mails",
    "exports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.middleware.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "NAME": os.environ.get("POSTGRES_DB", "klarbeleg"),
        "USER": os.environ.get("POSTGRES_USER", "klarbeleg"),
        "PASSWORD": env_required("POSTGRES_PASSWORD"),
        "ATOMIC_REQUESTS": True,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Anfragebegrenzungen gelten über alle Prozesse hinweg, deshalb liegt der Zähler in der Datenbank.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache",
    }
}

AUTH_USER_MODEL = "workspaces.User"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "de"
TIME_ZONE = "Europe/Berlin"
USE_TZ = True

# Die gebaute Oberfläche. Im Container liegt sie neben dem Backend.
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", BASE_DIR / "frontend_dist"))
STATIC_URL = "/static/"
if FRONTEND_DIST.is_dir():
    WHITENOISE_ROOT = FRONTEND_DIST
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/.+-[A-Za-z0-9_-]{8}\..+$"

# Belege liegen außerhalb des Web-Verzeichnisses und werden nur nach Rechteprüfung ausgeliefert.
FILES_ROOT = Path(os.environ.get("FILES_ROOT", "/data/files"))
MAX_UPLOAD_BYTES = 10_000_000
DEMO_MAX_UPLOADS = int(os.environ.get("DEMO_MAX_UPLOADS", "25"))
# Über alle Demos einer IP-Adresse am Tag, damit niemand mit neuen Demos das KI-Budget aufbraucht
DEMO_IP_UPLOADS = int(os.environ.get("DEMO_IP_UPLOADS", "30"))

# Adresse der Anwendung, für Links in Mails
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8090").rstrip("/")

# Mailversand. Ohne EMAIL_HOST erscheinen Mails nur im Postausgang.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Klarbeleg <klarbeleg@localhost>")
DEMO_MAILS_PER_WORKSPACE = int(os.environ.get("DEMO_MAILS_PER_WORKSPACE", "10"))
DEMO_MAILS_PER_DAY = int(os.environ.get("DEMO_MAILS_PER_DAY", "200"))
DEMO_CODES_PER_ADDRESS = 3

# Bot-Schutz vor dem Versand eines Bestätigungscodes. Ohne Schlüssel entfällt er (lokal).
TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "")
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "")

# Auslesen mit KI. Ohne Schlüssel bleibt die Anwendung voll benutzbar, nur ohne KI.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-6.1-terra")
# Leer heißt: direkt bei OpenAI. Für OpenRouter https://openrouter.ai/api/v1 eintragen.
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL") or None
AI_ENABLED = env_bool("AI_ENABLED", True)
AI_REASONING_EFFORT = os.environ.get("AI_REASONING_EFFORT", "")
AI_DAILY_CALLS = int(os.environ.get("AI_DAILY_CALLS", "300"))
AI_DAILY_BUDGET = Decimal(os.environ.get("AI_DAILY_BUDGET_USD", "1"))
AI_PRICE_INPUT_PER_MILLION = Decimal(os.environ.get("AI_PRICE_INPUT_PER_MILLION", "1.00"))
AI_PRICE_OUTPUT_PER_MILLION = Decimal(os.environ.get("AI_PRICE_OUTPUT_PER_MILLION", "5.00"))
DEMO_AI_CALLS = int(os.environ.get("DEMO_AI_CALLS", "15"))

COOKIE_SECURE = env_bool("COOKIE_SECURE", True)
SESSION_COOKIE_SECURE = COOKIE_SECURE
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["workspaces.access.CsrfSessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["workspaces.access.IsWorkspaceMember"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.environ.get("ANON_RATE", "60/min"),
        "user": os.environ.get("USER_RATE", "240/min"),
        "login": os.environ.get("LOGIN_RATE", "10/min"),
        "demo": os.environ.get("DEMO_RATE", "10/hour"),
        "upload": os.environ.get("UPLOAD_RATE", "60/hour"),
        "email": os.environ.get("EMAIL_RATE", "20/hour"),
    },
    # Anzahl der vorgeschalteten Proxys. Nur so lässt sich die Besucheradresse nicht fälschen.
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "0")),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Klarbeleg API",
    "VERSION": "1.0.0",
    "AUTHENTICATION_WHITELIST": [],
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "RoleEnum": "workspaces.models.Role",
        "InvoiceStatusEnum": "invoices.models.InvoiceStatus",
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "procrastinate": {"level": "WARNING"},
        "fontTools": {"level": "WARNING"},
        "pdfminer": {"level": "WARNING"},
    },
}

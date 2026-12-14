from django.core.exceptions import ImproperlyConfigured

from .base import *
from .storage import s3_storages


DEBUG = False


SECRET_KEY = env("DJANGO_SECRET_KEY")


ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS"
)


CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS"
)


CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[],
)


SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)


SECURE_SSL_REDIRECT = True


SESSION_COOKIE_SECURE = True

CSRF_COOKIE_SECURE = True


SECURE_HSTS_SECONDS = 31536000

SECURE_HSTS_INCLUDE_SUBDOMAINS = True

SECURE_HSTS_PRELOAD = True

STORAGES = s3_storages(env)
STATIC_ROOT = BASE_DIR / "staticfiles"
MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]
STORAGES["staticfiles"] = {
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
}

# Require an available scanner for operations that request malware scanning.
MALWARE_SCAN_ENABLED = True
MALWARE_SCAN_REQUIRED = True

EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=10)
RESEND_API_KEY = env("RESEND_API_KEY", default="").strip()
if env.bool("GMAIL_API_ENABLED", default=False):
    GMAIL_OAUTH_CLIENT_ID = env("GMAIL_OAUTH_CLIENT_ID")
    GMAIL_OAUTH_CLIENT_SECRET = env("GMAIL_OAUTH_CLIENT_SECRET")
    GMAIL_OAUTH_REFRESH_TOKEN = env("GMAIL_OAUTH_REFRESH_TOKEN")
    if not all((GMAIL_OAUTH_CLIENT_ID, GMAIL_OAUTH_CLIENT_SECRET, GMAIL_OAUTH_REFRESH_TOKEN)):
        raise ImproperlyConfigured("Set all three Gmail OAuth credentials when GMAIL_API_ENABLED is true.")
    DEFAULT_FROM_EMAIL = "Mzansi Marketplace <mzansimarketplace.admin@gmail.com>"
    EMAIL_BACKEND = "apps.notifications.gmail.GmailEmailBackend"
elif RESEND_API_KEY:
    EMAIL_BACKEND = "apps.notifications.resend.ResendEmailBackend"


CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_CACHE_URL"),
    },
}

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "NUM_PROXIES": env.int("DJANGO_TRUSTED_PROXY_COUNT", default=0),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "240/minute",
        "user": "600/minute",
        "directory_chat": "60/minute",
        "directory_chat_send": "12/minute",
        "register": "10/hour",
        "clerk_link": "20/hour",
        "directory_listing": "60/hour",
        "directory_event": "120/minute",
        "directory_report": "10/hour",
        "directory_review": "10/hour",
        "directory_support": "60/minute",
        "login": "20/minute",
        "refresh": "60/minute",
        "verify_email": "30/hour",
        "password_change": "10/hour",
        "password_reset": "10/hour",
        "password_reset_confirm": "20/hour",
    },
}

SPECTACULAR_SETTINGS = {
    **SPECTACULAR_SETTINGS,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
}

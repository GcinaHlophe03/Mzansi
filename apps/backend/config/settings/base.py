from pathlib import Path
from datetime import timedelta
from celery.schedules import crontab

import os
import environ


# ---------------------------------------------------------
# Paths
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent.parent


# ---------------------------------------------------------
# Environment
# ---------------------------------------------------------

env = environ.Env(
    DEBUG=(bool, False),
)

ENV_FILE = BASE_DIR / ".env"

if ENV_FILE.exists():
    environ.Env.read_env(ENV_FILE)


# ---------------------------------------------------------
# Core
# ---------------------------------------------------------

SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    default="unsafe-development-key-change-me",
)

DEBUG = env.bool("DEBUG", default=False)

ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS",
    default=[],
)


# ---------------------------------------------------------
# Applications
# ---------------------------------------------------------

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
    "drf_spectacular",
]


LOCAL_APPS = [
    "apps.accounts.apps.AccountsConfig",
    "apps.vendors.apps.VendorsConfig",
    "apps.stores.apps.StoresConfig",
    "apps.subscriptions.apps.SubscriptionsConfig",
    "apps.vendor_onboarding.apps.VendorOnboardingConfig",
    "apps.catalog.apps.CatalogConfig",
    "apps.offerings.apps.OfferingsConfig",
    "apps.products.apps.ProductsConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.service_offerings.apps.ServiceOfferingsConfig",
    "apps.bookings.apps.BookingsConfig",
    "apps.quotes.apps.QuotesConfig",
    "apps.rentals.apps.RentalsConfig",
    "apps.digital_goods.apps.DigitalGoodsConfig",
    "apps.carts.apps.CartsConfig",
    "apps.promotions.apps.PromotionsConfig",
    "apps.checkout.apps.CheckoutConfig",
    "apps.orders.apps.OrdersConfig",
    "apps.payments.apps.PaymentsConfig",
    "apps.finance.apps.FinanceConfig",
    "apps.shipping.apps.ShippingConfig",
    "apps.reviews.apps.ReviewsConfig",
    "apps.saved_items.apps.SavedItemsConfig",
    "apps.messaging.apps.MessagingConfig",
    "apps.notifications.apps.NotificationsConfig",
    "apps.search.apps.SearchConfig",
    "apps.analytics.apps.AnalyticsConfig",
    "apps.api.apps.APIConfig",
    "apps.moderation.apps.ModerationConfig",
    "apps.uploads.apps.UploadsConfig",
    "storages",
]


INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + LOCAL_APPS
)


# ---------------------------------------------------------
# Middleware
# ---------------------------------------------------------

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    "corsheaders.middleware.CorsMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",

    "django.middleware.csrf.CsrfViewMiddleware",

    "django.contrib.auth.middleware.AuthenticationMiddleware",

    "django.contrib.messages.middleware.MessageMiddleware",

    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ---------------------------------------------------------
# URLs
# ---------------------------------------------------------

ROOT_URLCONF = "config.urls"


# ---------------------------------------------------------
# Templates
# ---------------------------------------------------------

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",

        "DIRS": [
            BASE_DIR / "templates",
        ],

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


# ---------------------------------------------------------
# WSGI / ASGI
# ---------------------------------------------------------

WSGI_APPLICATION = "config.wsgi.application"

ASGI_APPLICATION = "config.asgi.application"


# ---------------------------------------------------------
# Database - PostgreSQL
# ---------------------------------------------------------

DATABASES = {
    "default": env.db("DATABASE_URL")
}


# ---------------------------------------------------------
# Password validation
# ---------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ---------------------------------------------------------
# Internationalization
# ---------------------------------------------------------

LANGUAGE_CODE = "en-za"

TIME_ZONE = "Africa/Johannesburg"

USE_I18N = True

USE_TZ = True


# ---------------------------------------------------------
# Static / Media
# ---------------------------------------------------------

STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"


MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ---------------------------------------------------------
# Primary Keys
# ---------------------------------------------------------

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.clerk_auth.ClerkAuthentication",
        (
            "apps.accounts.authentication."
            "MzansiJWTAuthentication"
        ),
    ],

    "DEFAULT_PERMISSION_CLASSES": [
        (
            "rest_framework.permissions."
            "IsAuthenticated"
        ),
    ],

    "DEFAULT_SCHEMA_CLASS": (
        "drf_spectacular.openapi.AutoSchema"
    ),

    "DEFAULT_FILTER_BACKENDS": [
        (
            "django_filters.rest_framework."
            "DjangoFilterBackend"
        ),
    ],

    "DEFAULT_PAGINATION_CLASS": (
        "rest_framework.pagination."
        "PageNumberPagination"
    ),

    "PAGE_SIZE": 20,

    "EXCEPTION_HANDLER": (
        "apps.api.exceptions."
        "mzansi_exception_handler"
    ),
}


# ---------------------------------------------------------
# OpenAPI
# ---------------------------------------------------------

SPECTACULAR_SETTINGS = {
    "TITLE": "Mzansi Marketplace API",

    "DESCRIPTION": (
        "Backend API for the Mzansi Marketplace platform."
    ),

    "VERSION": "1.0.0",

    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "SellerOrderStatusEnum": "apps.orders.models.SellerOrder.Status",
        "SellerStoreStatusEnum": "apps.stores.models.Store.Status",
    },
}


# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[],
)


# ---------------------------------------------------------
# Authentication
# ---------------------------------------------------------

AUTH_USER_MODEL = "accounts.User"


JWT_ACCESS_SECRET = env(
    "JWT_ACCESS_SECRET",
    default=SECRET_KEY,
)

JWT_REFRESH_SECRET = env(
    "JWT_REFRESH_SECRET",
    default=SECRET_KEY,
)

JWT_ALGORITHM = "HS256"

JWT_ACCESS_LIFETIME = timedelta(
    minutes=15,
)

JWT_REFRESH_LIFETIME = timedelta(
    days=30,
)


CELERY_BROKER_URL = env(
    "CELERY_BROKER_URL",
    default="redis://127.0.0.1:6379/0",
)

CELERY_RESULT_BACKEND = env(
    "CELERY_RESULT_BACKEND",
    default="redis://127.0.0.1:6379/1",
)

CELERY_ACCEPT_CONTENT = [
    "json",
]

CELERY_TASK_SERIALIZER = "json"

CELERY_RESULT_SERIALIZER = "json"

CELERY_TIMEZONE = TIME_ZONE

CELERY_ENABLE_UTC = True

CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

CELERY_TASK_TRACK_STARTED = True

CELERY_RESULT_EXPIRES = 3600

CELERY_TASK_ALWAYS_EAGER = env.bool(
    "CELERY_TASK_ALWAYS_EAGER",
    default=False,
)

WEB_URL = env(
    "WEB_URL",
    default="http://localhost:3000",
).strip()

DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL",
    default=(
        "Mzansi Marketplace "
        "<no-reply@mzansi.local>"
    ),
)

CELERY_BEAT_SCHEDULE = {
    "notification-delivery-recovery": {
        "task": (
            "apps.notifications.tasks."
            "dispatch_pending_notification_deliveries"
        ),
        "schedule": 60.0,
    },

    "expire-stock-reservations": {
        "task": (
            "apps.inventory.tasks."
            "expire_stock_reservations"
        ),
        "schedule": 60.0,
    },

    "expire-booking-holds": {
        "task": (
            "apps.bookings.tasks."
            "expire_booking_holds"
        ),
        "schedule": 60.0,
    },

    "expire-rental-holds": {
        "task": (
            "apps.rentals.tasks."
            "expire_rental_holds"
        ),
        "schedule": 60.0,
    },

    "process-offering-alerts": {
        "task": (
            "apps.saved_items.tasks."
            "process_offering_alerts"
        ),
        "schedule": 900.0,
    },

    "rebuild-daily-vendor-analytics": {
        "task": (
            "apps.analytics.tasks."
            "rebuild_daily_vendor_analytics"
        ),
        "schedule": crontab(
            hour=1,
            minute=15,
        ),
    },

    "cleanup-expired-security-tokens": {
        "task": (
            "apps.accounts.tasks."
            "cleanup_expired_security_tokens"
        ),
        "schedule": crontab(
            hour=2,
            minute=30,
        ),
    },

        "purge-expired-moderation-evidence": {
        "task": (
            "apps.moderation.tasks."
            "purge_expired_moderation_evidence"
        ),
        "schedule": 21600.0,
    },
    "reconcile-quarantined-uploads": {
    "task": (
        "apps.uploads.tasks."
        "reconcile_quarantined_uploads"
    ),
    "schedule": 900.0,
    },
}

MALWARE_SCAN_ENABLED = (
    os.environ.get(
        "MALWARE_SCAN_ENABLED",
        "0",
    )
    .strip()
    .lower()
    in {
        "1",
        "true",
        "yes",
        "on",
    }
)

MALWARE_SCAN_REQUIRED = (
    os.environ.get(
        "MALWARE_SCAN_REQUIRED",
        "0",
    )
    .strip()
    .lower()
    in {
        "1",
        "true",
        "yes",
        "on",
    }
)

MALWARE_SCAN_HOST = os.environ.get(
    "MALWARE_SCAN_HOST",
    "127.0.0.1",
)

MALWARE_SCAN_PORT = int(
    os.environ.get(
        "MALWARE_SCAN_PORT",
        "3310",
    )
)

MALWARE_SCAN_TIMEOUT = float(
    os.environ.get(
        "MALWARE_SCAN_TIMEOUT",
        "20",
    )
)

S3_QUARANTINE_BUCKET = os.environ.get(
    "S3_QUARANTINE_BUCKET",
    "mzansi-quarantine",
)

ALLOW_FAKE_PAYMENTS = False

PUBLIC_API_URL = env("PUBLIC_API_URL", default="").strip()
PAYFAST_ENABLED = env.bool("PAYFAST_ENABLED", default=False)
PAYFAST_SANDBOX = env.bool("PAYFAST_SANDBOX", default=True)
PAYFAST_MERCHANT_ID = env("PAYFAST_MERCHANT_ID", default="").strip()
PAYFAST_MERCHANT_KEY = env("PAYFAST_MERCHANT_KEY", default="").strip()
PAYFAST_PASSPHRASE = env("PAYFAST_PASSPHRASE", default="").strip()

# Store, directory listing and offering photos can use database storage.
# Existing object URLs and non-image offering media keep their storage backend.
DIRECTORY_DATABASE_PHOTOS = env.bool("DIRECTORY_DATABASE_PHOTOS", default=True)


CORS_EXPOSE_HEADERS = ["Retry-After"]

CLERK_ISSUER = env("CLERK_ISSUER", default="").strip().rstrip("/")
CLERK_SECRET_KEY = env("CLERK_SECRET_KEY", default="").strip()
CLERK_ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in env.list("CLERK_ALLOWED_ORIGINS", default=[]) if origin.strip()
]

PAYFAST_BUSINESS_BILLING_ENABLED = env.bool("PAYFAST_BUSINESS_BILLING_ENABLED", default=False)
PAYFAST_BUSINESS_PLAN_CODE = env("PAYFAST_BUSINESS_PLAN_CODE", default="").strip()
PAYFAST_BUSINESS_PLAN_CODES = env.list("PAYFAST_BUSINESS_PLAN_CODES", default=[])

PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", default="").strip()
PAYSTACK_CALLBACK_URL = env("PAYSTACK_CALLBACK_URL", default="")

# Receiving details only. Never request payer account or card credentials.
EFT_RECIPIENT = {
    key: env(f"EFT_{key.upper()}", default="").strip()
    for key in ("bank_name", "account_holder", "account_number", "branch_code", "account_type")
}

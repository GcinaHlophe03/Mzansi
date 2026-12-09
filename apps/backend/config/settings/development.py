from .base import *
from .storage import s3_storages


DEBUG = True


ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
]


CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:8081",
]


EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

ALLOW_FAKE_PAYMENTS = True

STORAGES = s3_storages(env, development=True)

# Keep local logo and cover uploads usable without a running S3 emulator.
SERVE_LOCAL_PUBLIC_MEDIA = env.bool(
    "DEV_LOCAL_PUBLIC_MEDIA", default=not bool(env("S3_ENDPOINT_URL", default="")),
)
if SERVE_LOCAL_PUBLIC_MEDIA:
    PUBLIC_MEDIA_ROOT = BASE_DIR / "media" / "public"
    PUBLIC_MEDIA_URL = "/media/public/"
    STORAGES["public"] = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": PUBLIC_MEDIA_ROOT, "base_url": PUBLIC_MEDIA_URL},
    }

from .base import *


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


EMAIL_BACKEND = (
    "django.core.mail.backends.console.EmailBackend"
)

EMAIL_BACKEND = (
    "django.core.mail.backends.console."
    "EmailBackend"
)

STORAGES = {
    "default": {
        "BACKEND": (
            "storages.backends.s3.S3Storage"
        ),
        "OPTIONS": {
            "bucket_name": env(
                "S3_PRIVATE_BUCKET",
                default="mzansi-private",
            ),
            "access_key": env(
                "S3_ACCESS_KEY_ID",
                default="test",
            ),
            "secret_key": env(
                "S3_SECRET_ACCESS_KEY",
                default="test",
            ),
            "endpoint_url": env(
                "S3_ENDPOINT_URL",
                default=(
                    "http://127.0.0.1:4566"
                ),
            ),
            "region_name": env(
                "S3_REGION_NAME",
                default="us-east-1",
            ),
            "addressing_style": "path",
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": True,
            "querystring_expire": env.int(
                "S3_PRIVATE_URL_EXPIRE",
                default=300,
            ),
            "file_overwrite": False,
        },
    },

    "private": {
        "BACKEND": (
            "storages.backends.s3.S3Storage"
        ),
        "OPTIONS": {
            "bucket_name": env(
                "S3_PRIVATE_BUCKET",
                default="mzansi-private",
            ),
            "access_key": env(
                "S3_ACCESS_KEY_ID",
                default="test",
            ),
            "secret_key": env(
                "S3_SECRET_ACCESS_KEY",
                default="test",
            ),
            "endpoint_url": env(
                "S3_ENDPOINT_URL",
                default=(
                    "http://127.0.0.1:4566"
                ),
            ),
            "region_name": env(
                "S3_REGION_NAME",
                default="us-east-1",
            ),
            "addressing_style": "path",
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": True,
            "querystring_expire": env.int(
                "S3_PRIVATE_URL_EXPIRE",
                default=300,
            ),
            "file_overwrite": False,
        },
    },

    "public": {
        "BACKEND": (
            "storages.backends.s3.S3Storage"
        ),
        "OPTIONS": {
            "bucket_name": env(
                "S3_PUBLIC_BUCKET",
                default="mzansi-public",
            ),
            "access_key": env(
                "S3_ACCESS_KEY_ID",
                default="test",
            ),
            "secret_key": env(
                "S3_SECRET_ACCESS_KEY",
                default="test",
            ),
            "endpoint_url": env(
                "S3_ENDPOINT_URL",
                default=(
                    "http://127.0.0.1:4566"
                ),
            ),
            "region_name": env(
                "S3_REGION_NAME",
                default="us-east-1",
            ),
            "addressing_style": "path",
            "signature_version": "s3v4",
            "default_acl": None,
            "querystring_auth": False,
            "file_overwrite": False,
        },
    },

    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage."
            "StaticFilesStorage"
        ),
    },
    
}

# ---------------------------------------------------------------------------
# Quarantine object storage
# ---------------------------------------------------------------------------

STORAGES["quarantine"] = {
    "BACKEND": "apps.common.files.backends.QuarantineS3Storage",
    "OPTIONS": {
        **STORAGES["private"]["OPTIONS"],
        "bucket_name": os.environ.get(
            "S3_QUARANTINE_BUCKET",
            "mzansi-quarantine",
        ),
        "querystring_auth": False,
        "file_overwrite": False,
    },
}
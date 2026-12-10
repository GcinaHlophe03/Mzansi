from django.core.exceptions import ImproperlyConfigured


S3_BACKEND = "storages.backends.s3.S3Storage"


def s3_storages(env, *, development=False):
    endpoint = "http://127.0.0.1:4566" if development else None
    options = {
        "endpoint_url": env("S3_ENDPOINT_URL", default=endpoint) or None,
        "region_name": env("S3_REGION_NAME", default="us-east-1"),
        "addressing_style": env("S3_ADDRESSING_STYLE", default="path"),
        "signature_version": "s3v4",
        "default_acl": None,
        "file_overwrite": False,
        "querystring_expire": env.int("S3_PRIVATE_URL_EXPIRE", default=300),
        "access_key": env("S3_ACCESS_KEY_ID", default="test" if development else None) or None,
        "secret_key": env("S3_SECRET_ACCESS_KEY", default="test" if development else None) or None,
    }
    storages = {}
    bucket_defaults = {
        "private": "mzansi-private",
        "public": "mzansi-public",
        "quarantine": "mzansi-quarantine",
    }
    for alias, default_bucket in bucket_defaults.items():
        variable = f"S3_{alias.upper()}_BUCKET"
        bucket = env(variable, default=default_bucket) if development else env(variable)
        storages[alias] = {
            "BACKEND": (
                "apps.common.files.backends.QuarantineS3Storage"
                if alias == "quarantine"
                else S3_BACKEND
            ),
            "OPTIONS": {
                **options,
                "bucket_name": bucket,
                "querystring_auth": alias == "private",
            },
        }
    public_options = storages["public"]["OPTIONS"]
    public_domain = env("S3_PUBLIC_CUSTOM_DOMAIN", default="").strip()
    if public_domain:
        public_options["custom_domain"] = public_domain
        public_options["url_protocol"] = "https:"
    else:
        public_options["querystring_auth"] = env.bool("S3_PUBLIC_SIGNED_URLS", default=False)

    if not development:
        buckets = {storage["OPTIONS"]["bucket_name"] for storage in storages.values()}
        if len(buckets) != len(bucket_defaults) or not all(buckets):
            raise ImproperlyConfigured("Use distinct S3 buckets for public, private, and quarantine storage.")

    storages["default"] = storages["private"]
    storages["staticfiles"] = {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    }
    return storages

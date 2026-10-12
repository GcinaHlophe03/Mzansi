from storages.backends.s3 import S3Storage


class QuarantineS3Storage(S3Storage):
    """
    Storage backend for untrusted uploads awaiting malware scanning.

    Quarantine objects must never be exposed directly to application
    users through generated URLs.

    Files may only be accessed internally by trusted backend processes,
    such as the malware scanning Celery worker.
    """

    def url(self, name, *args, **kwargs):
        raise ValueError(
            "Quarantine objects cannot be exposed through URLs."
        )
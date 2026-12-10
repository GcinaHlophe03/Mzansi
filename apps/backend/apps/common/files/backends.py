from django.core.files.storage import InMemoryStorage
from storages.backends.s3 import S3Storage


class QuarantineStorageMixin:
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


class QuarantineS3Storage(QuarantineStorageMixin, S3Storage):
    pass


class QuarantineMemoryStorage(QuarantineStorageMixin, InMemoryStorage):
    pass

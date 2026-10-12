from django.core.files.storage import storages


def public_storage():
    """
    Return the configured public object-storage backend.

    Used for assets intentionally accessible without authentication,
    such as product images, offering media, store logos and banners.
    """
    return storages["public"]


def private_storage():
    """
    Return the configured trusted private object-storage backend.

    Private objects may only be exposed after application-level
    authorization, normally through short-lived signed URLs.
    """
    return storages["private"]


def quarantine_storage():
    """
    Return the isolated storage backend for untrusted uploads.

    Objects stored here have not yet passed malware scanning and must
    never be exposed directly to users.
    """
    return storages["quarantine"]
from django.core.files.storage import storages


def public_storage():
    """
    Return the configured public object-storage backend.

    Kept as a callable so Django migrations can safely
    serialize references to this storage configuration.
    """

    return storages["public"]


def private_storage():
    """
    Return the configured private object-storage backend.

    Private objects must never be exposed by constructing
    URLs manually. Access should go through the signed URL
    helpers in this package after authorization.
    """

    return storages["private"]
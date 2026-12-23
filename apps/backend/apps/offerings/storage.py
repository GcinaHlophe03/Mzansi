import logging
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError

from apps.common.files.validators import PUBLIC_IMAGE_EXTENSIONS
from apps.stores.photo_storage import DirectoryPhotoStorage

logger = logging.getLogger(__name__)


class OfferingStorageUnavailable(Exception):
    pass


class OfferingMediaStorage(DirectoryPhotoStorage):
    def stores_in_database(self, name):
        return super().stores_in_database(name) and Path(name).suffix.lower() in PUBLIC_IMAGE_EXTENSIONS

    def _save(self, name, content):
        if self.stores_in_database(name):
            return super()._save(name, content)
        try:
            return super()._save(name, content)
        except (BotoCoreError, ClientError, OSError) as exc:
            logger.warning("Offering object-storage upload failed (%s)", type(exc).__name__)
            raise OfferingStorageUnavailable from exc


def offering_media_storage():
    return OfferingMediaStorage()

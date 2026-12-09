from io import BytesIO
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import Storage, storages
from django.urls import reverse
from PIL import Image, ImageOps, UnidentifiedImageError

PHOTO_PREFIX = "directory-photo/"
PHOTO_SALT = "mzansi.directory-photo"
PHOTO_URL_LIFETIME = 3600
MAX_PIXELS = 24_000_000
MAX_OUTPUT_BYTES = 256 * 1024


def encode_photo(content):
    """Store a web-sized image without retaining the original or its metadata."""
    try:
        content.seek(0)
        with Image.open(content) as source:
            if source.width * source.height > MAX_PIXELS:
                raise ValidationError("Choose an image smaller than 24 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGBA")
            image.thumbnail((1600, 1600))
            for quality in (84, 70, 55, 40):
                output = BytesIO()
                image.save(output, format="WEBP", quality=quality)
                if output.tell() <= MAX_OUTPUT_BYTES:
                    return output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValidationError("This image could not be processed. Try a smaller JPG, PNG or WebP.") from exc
    raise ValidationError("This image is too detailed to store at web size. Try resizing it first.")


def prepare_directory_photo(upload):
    if settings.DIRECTORY_DATABASE_PHOTOS:
        upload.directory_photo_bytes = encode_photo(upload)
        upload.seek(0)
    return upload


class DirectoryPhotoStorage(Storage):
    """Keep web-sized directory photos on Postgres and resolve legacy object keys."""

    def stores_in_database(self, name):
        return settings.DIRECTORY_DATABASE_PHOTOS

    def get_available_name(self, name, max_length=None):
        if not self.stores_in_database(name):
            return storages["public"].get_available_name(name, max_length)
        return name

    def _save(self, name, content):
        if not self.stores_in_database(name):
            return storages["public"].save(name, content)
        from apps.stores.models import DirectoryPhoto

        data = getattr(content, "directory_photo_bytes", None)
        photo = DirectoryPhoto.objects.create(data=data if data is not None else encode_photo(content))
        return f"{PHOTO_PREFIX}{photo.pk}"

    def _open(self, name, mode="rb"):
        if not name.startswith(PHOTO_PREFIX):
            return storages["public"].open(name, mode)
        from apps.stores.models import DirectoryPhoto

        photo = DirectoryPhoto.objects.filter(pk=UUID(name.removeprefix(PHOTO_PREFIX))).first()
        if photo is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(photo.data), name=name)

    def size(self, name):
        if not name.startswith(PHOTO_PREFIX):
            return storages["public"].size(name)
        with self.open(name) as photo:
            return photo.size

    def exists(self, name):
        if not name.startswith(PHOTO_PREFIX):
            return storages["public"].exists(name)
        from apps.stores.models import DirectoryPhoto

        return DirectoryPhoto.objects.filter(pk=UUID(name.removeprefix(PHOTO_PREFIX))).exists()

    def delete(self, name):
        if not name.startswith(PHOTO_PREFIX):
            return storages["public"].delete(name)
        from apps.stores.models import DirectoryPhoto

        DirectoryPhoto.objects.filter(pk=UUID(name.removeprefix(PHOTO_PREFIX))).delete()

    def url(self, name):
        if not name.startswith(PHOTO_PREFIX):
            return storages["public"].url(name)
        photo_id = name.removeprefix(PHOTO_PREFIX)
        token = signing.dumps(photo_id, salt=PHOTO_SALT)
        return reverse("directory-photo", kwargs={"photo_id": photo_id}) + "?" + urlencode({"token": token})


directory_photo_storage = DirectoryPhotoStorage()


def store_photo_storage():
    return directory_photo_storage

from pathlib import Path

from django.core.exceptions import (
    ValidationError,
)

from PIL import (
    Image,
    UnidentifiedImageError,
)


MEBIBYTE = 1024 * 1024

MAX_PUBLIC_IMAGE_SIZE = (
    10 * MEBIBYTE
)

MAX_PUBLIC_MEDIA_SIZE = (
    50 * MEBIBYTE
)

MAX_PRIVATE_DOCUMENT_SIZE = (
    20 * MEBIBYTE
)

MAX_PRIVATE_ATTACHMENT_SIZE = (
    50 * MEBIBYTE
)


PUBLIC_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".gif",
}

PUBLIC_VIDEO_EXTENSIONS = {
    ".mp4",
    ".webm",
    ".mov",
}

PUBLIC_DOCUMENT_EXTENSIONS = {
    ".pdf",
}

PUBLIC_MEDIA_EXTENSIONS = (
    PUBLIC_IMAGE_EXTENSIONS
    | PUBLIC_VIDEO_EXTENSIONS
    | PUBLIC_DOCUMENT_EXTENSIONS
)

PRIVATE_DOCUMENT_EXTENSIONS = (
    PUBLIC_IMAGE_EXTENSIONS
    | PUBLIC_DOCUMENT_EXTENSIONS
)

PRIVATE_ATTACHMENT_EXTENSIONS = (
    PUBLIC_IMAGE_EXTENSIONS
    | PUBLIC_VIDEO_EXTENSIONS
    | PUBLIC_DOCUMENT_EXTENSIONS
)


IMAGE_EXTENSION_FORMATS = {
    ".jpg": {
        "JPEG",
    },
    ".jpeg": {
        "JPEG",
    },
    ".png": {
        "PNG",
    },
    ".webp": {
        "WEBP",
    },
    ".gif": {
        "GIF",
    },
}


def _extension(
    file,
):
    return (
        Path(file.name)
        .suffix
        .lower()
    )


def _remember_position(
    file,
):
    try:
        return file.tell()
    except (
        AttributeError,
        OSError,
    ):
        return None


def _restore_position(
    file,
    position,
):
    if position is None:
        return

    try:
        file.seek(position)
    except (
        AttributeError,
        OSError,
    ):
        pass


def _file_size(
    file,
):
    size = getattr(
        file,
        "size",
        None,
    )

    if size is not None:
        return size

    position = _remember_position(
        file
    )

    try:
        file.seek(
            0,
            2,
        )

        size = file.tell()

    except (
        AttributeError,
        OSError,
    ) as exc:
        raise ValidationError(
            "Could not determine file size."
        ) from exc

    finally:
        _restore_position(
            file,
            position,
        )

    return size


def _read_head(
    file,
    length=32,
):
    position = _remember_position(
        file
    )

    try:
        file.seek(0)
        return file.read(length)

    finally:
        _restore_position(
            file,
            position,
        )


def _validate_size(
    file,
    *,
    maximum,
    message,
):
    if _file_size(file) > maximum:
        raise ValidationError(
            message
        )


def _validate_image_content(
    file,
):
    extension = _extension(
        file
    )

    expected_formats = (
        IMAGE_EXTENSION_FORMATS.get(
            extension
        )
    )

    if not expected_formats:
        raise ValidationError(
            "Unsupported image extension."
        )

    position = _remember_position(
        file
    )

    try:
        file.seek(0)

        with Image.open(file) as image:
            detected_format = (
                image.format
            )

            image.verify()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise ValidationError(
            (
                "The uploaded file is not "
                "a valid image."
            )
        ) from exc

    finally:
        _restore_position(
            file,
            position,
        )

    if (
        detected_format
        not in expected_formats
    ):
        raise ValidationError(
            (
                "The image content does not "
                "match its filename extension."
            )
        )


def _validate_pdf_content(
    file,
):
    header = _read_head(
        file,
        5,
    )

    if header != b"%PDF-":
        raise ValidationError(
            (
                "The uploaded file is not "
                "a valid PDF document."
            )
        )


def _validate_webm_content(
    file,
):
    header = _read_head(
        file,
        4,
    )

    if header != (
        b"\x1a\x45\xdf\xa3"
    ):
        raise ValidationError(
            (
                "The uploaded file is not "
                "a valid WEBM container."
            )
        )


def _validate_iso_video_container(
    file,
):
    header = _read_head(
        file,
        12,
    )

    if (
        len(header) < 12
        or header[4:8] != b"ftyp"
    ):
        raise ValidationError(
            (
                "The uploaded file is not "
                "a valid MP4/MOV container."
            )
        )


def _validate_video_content(
    file,
):
    extension = _extension(
        file
    )

    if extension == ".webm":
        _validate_webm_content(
            file
        )
        return

    if extension in {
        ".mp4",
        ".mov",
    }:
        _validate_iso_video_container(
            file
        )
        return

    raise ValidationError(
        "Unsupported video format."
    )


def validate_public_image(
    file,
):
    _validate_size(
        file,
        maximum=(
            MAX_PUBLIC_IMAGE_SIZE
        ),
        message=(
            "Image files may not "
            "exceed 10 MB."
        ),
    )

    extension = _extension(
        file
    )

    if (
        extension
        not in PUBLIC_IMAGE_EXTENSIONS
    ):
        raise ValidationError(
            (
                "Unsupported image type. "
                "Allowed formats are JPG, "
                "JPEG, PNG, WEBP and GIF."
            )
        )

    _validate_image_content(
        file
    )


def validate_public_media(
    file,
):
    _validate_size(
        file,
        maximum=(
            MAX_PUBLIC_MEDIA_SIZE
        ),
        message=(
            "Public media files may not "
            "exceed 50 MB."
        ),
    )

    extension = _extension(
        file
    )

    if (
        extension
        not in PUBLIC_MEDIA_EXTENSIONS
    ):
        raise ValidationError(
            (
                "Unsupported public media "
                "type."
            )
        )

    if (
        extension
        in PUBLIC_IMAGE_EXTENSIONS
    ):
        _validate_image_content(
            file
        )
        return

    if (
        extension
        in PUBLIC_VIDEO_EXTENSIONS
    ):
        _validate_video_content(
            file
        )
        return

    if extension == ".pdf":
        _validate_pdf_content(
            file
        )
        return

    raise ValidationError(
        "Unsupported public media type."
    )

def detect_public_media_kind(
    file,
):
    """
    Validate public media and return its canonical
    marketplace media kind.

    Returns one of:
        IMAGE
        VIDEO
        OTHER
    """

    validate_public_media(
        file
    )

    extension = _extension(
        file
    )

    if (
        extension
        in PUBLIC_IMAGE_EXTENSIONS
    ):
        return "IMAGE"

    if (
        extension
        in PUBLIC_VIDEO_EXTENSIONS
    ):
        return "VIDEO"

    if (
        extension
        in PUBLIC_DOCUMENT_EXTENSIONS
    ):
        return "OTHER"

    raise ValidationError(
        "Unsupported public media type."
    )


def validate_public_media_kind(
    *,
    file,
    media_type,
):
    detected_kind = (
        detect_public_media_kind(
            file
        )
    )

    if media_type != detected_kind:
        raise ValidationError(
            (
                "Declared media type does not "
                "match the uploaded file. "
                f"Expected {detected_kind}, "
                f"received {media_type}."
            )
        )

    return detected_kind

def validate_private_document(
    file,
):
    """
    KYC/verification-style private document.

    Allows verified images and PDFs only.
    """

    _validate_size(
        file,
        maximum=(
            MAX_PRIVATE_DOCUMENT_SIZE
        ),
        message=(
            "Private documents may not "
            "exceed 20 MB."
        ),
    )

    extension = _extension(
        file
    )

    if (
        extension
        not in PRIVATE_DOCUMENT_EXTENSIONS
    ):
        raise ValidationError(
            (
                "Private documents must be "
                "JPG, JPEG, PNG, WEBP, GIF "
                "or PDF."
            )
        )

    if (
        extension
        in PUBLIC_IMAGE_EXTENSIONS
    ):
        _validate_image_content(
            file
        )
        return

    _validate_pdf_content(
        file
    )


def validate_private_attachment(
    file,
):
    """
    Generic private evidence/attachment validator.

    Suitable for quote attachments, rental evidence,
    dispute evidence and support attachments.

    Digital-product delivery uses a separate validator
    in Stage 33D because its size/type policy differs.
    """

    _validate_size(
        file,
        maximum=(
            MAX_PRIVATE_ATTACHMENT_SIZE
        ),
        message=(
            "Private attachments may not "
            "exceed 50 MB."
        ),
    )

    extension = _extension(
        file
    )

    if (
        extension
        not in PRIVATE_ATTACHMENT_EXTENSIONS
    ):
        raise ValidationError(
            "Unsupported private attachment type."
        )

    if (
        extension
        in PUBLIC_IMAGE_EXTENSIONS
    ):
        _validate_image_content(
            file
        )
        return

    if (
        extension
        in PUBLIC_VIDEO_EXTENSIONS
    ):
        _validate_video_content(
            file
        )
        return

    _validate_pdf_content(
        file
    )

MAX_PRIVATE_IMAGE_SIZE = (
    10 * MEBIBYTE
)


def validate_private_image(
    file,
):
    _validate_size(
        file,
        maximum=(
            MAX_PRIVATE_IMAGE_SIZE
        ),
        message=(
            "Private images may not "
            "exceed 10 MB."
        ),
    )

    extension = _extension(
        file
    )

    if (
        extension
        not in PUBLIC_IMAGE_EXTENSIONS
    ):
        raise ValidationError(
            (
                "Unsupported image type. "
                "Allowed formats are JPG, "
                "JPEG, PNG, WEBP and GIF."
            )
        )

    _validate_image_content(
        file
    )    
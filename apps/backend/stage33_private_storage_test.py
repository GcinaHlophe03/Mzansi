import io
import uuid
from urllib.request import (
    urlopen,
)

from django.core.files.base import (
    ContentFile,
)
from django.core.files.storage import (
    storages,
)

from PIL import Image

from apps.common.files.private import (
    private_download_url,
)


def heading(
    text,
):
    print()
    print("=" * 70)
    print(text)
    print("=" * 70)


def make_png_bytes():
    buffer = io.BytesIO()

    image = Image.new(
        "RGB",
        (32, 32),
    )

    image.save(
        buffer,
        format="PNG",
    )

    return buffer.getvalue()


heading(
    "STAGE 33C.1 - PRIVATE STORAGE TEST"
)


private_storage = (
    storages["private"]
)

public_storage = (
    storages["public"]
)


print(
    "Private bucket:",
    private_storage.bucket_name,
)

print(
    "Public bucket:",
    public_storage.bucket_name,
)


assert (
    private_storage.bucket_name
    == "mzansi-private"
)

assert (
    private_storage.bucket_name
    != public_storage.bucket_name
)


heading(
    "1. SAVE PRIVATE OBJECT"
)


key = (
    "stage33-private-test/"
    f"{uuid.uuid4().hex}.png"
)


saved_name = (
    private_storage.save(
        key,
        ContentFile(
            make_png_bytes()
        ),
    )
)


print(
    "Saved:",
    saved_name,
)


assert private_storage.exists(
    saved_name
)


print(
    "PASS: object exists in "
    "mzansi-private"
)


heading(
    "2. GENERATE SIGNED URL"
)


class PrivateFileProxy:
    def __init__(
        self,
        *,
        name,
        storage,
    ):
        self.name = name
        self.storage = storage


file_proxy = PrivateFileProxy(
    name=saved_name,
    storage=private_storage,
)


signed_url = private_download_url(
    file=file_proxy,
    expires=300,
)


print(
    "Signed URL generated."
)


lower_url = (
    signed_url.lower()
)


assert (
    "x-amz-signature="
    in lower_url
)

assert (
    "x-amz-credential="
    in lower_url
)

assert (
    "x-amz-expires=300"
    in lower_url
)


print(
    "PASS: URL contains "
    "AWS signature parameters"
)


heading(
    "3. READ THROUGH SIGNED URL"
)


with urlopen(
    signed_url,
    timeout=10,
) as result:
    status_code = (
        result.status
    )

    payload = (
        result.read()
    )


assert status_code == 200
assert len(payload) > 0


print(
    "PASS: signed URL "
    "downloads private object"
)


heading(
    "4. EXPIRY LIMIT"
)


try:
    private_download_url(
        file=file_proxy,
        expires=7200,
    )

except ValueError:
    print(
        "PASS: excessive signed "
        "URL lifetime rejected"
    )

else:
    raise AssertionError(
        (
            "Signed URL expiry limit "
            "was not enforced."
        )
    )


heading(
    "5. PUBLIC STORAGE REJECTED"
)


public_key = (
    "stage33-private-test/"
    f"{uuid.uuid4().hex}.png"
)


public_name = (
    public_storage.save(
        public_key,
        ContentFile(
            make_png_bytes()
        ),
    )
)


public_proxy = PrivateFileProxy(
    name=public_name,
    storage=public_storage,
)


try:
    private_download_url(
        file=public_proxy
    )

except ValueError:
    print(
        "PASS: public object cannot "
        "use private URL helper"
    )

else:
    raise AssertionError(
        (
            "Public storage was accepted "
            "as private storage."
        )
    )


heading(
    "6. CLEAN UP"
)


private_storage.delete(
    saved_name
)

public_storage.delete(
    public_name
)


assert not private_storage.exists(
    saved_name
)

assert not public_storage.exists(
    public_name
)


print(
    "Temporary objects removed."
)


heading(
    "STAGE 33C.1 PASSED"
)


print(
    "Private bucket isolation   PASS"
)

print(
    "Signed URL generation      PASS"
)

print(
    "300 second expiry          PASS"
)

print(
    "Signed object download     PASS"
)

print(
    "Public/private separation  PASS"
)

print()
print(
    "Private file foundation "
    "is operational."
)

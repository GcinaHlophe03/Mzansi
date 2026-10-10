import io
import uuid
from urllib.request import (
    urlopen,
)

from django.contrib.auth import (
    get_user_model,
)
from django.core.files.storage import (
    storages,
)
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)

from PIL import Image

from rest_framework.test import (
    APIClient,
)

from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationDocument,
)
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


User = get_user_model()


def heading(
    text,
):
    print()
    print("=" * 70)
    print(text)
    print("=" * 70)


def make_png(
    name,
):
    buffer = io.BytesIO()

    image = Image.new(
        "RGB",
        (40, 40),
    )

    image.save(
        buffer,
        format="PNG",
    )

    return SimpleUploadedFile(
        name=name,
        content=buffer.getvalue(),
        content_type="image/png",
    )


def assert_status(
    response,
    expected,
    label,
):
    if response.status_code != expected:
        print(
            f"FAILED: {label}"
        )

        print(
            "Expected:",
            expected,
        )

        print(
            "Actual:",
            response.status_code,
        )

        try:
            print(
                response.json()
            )
        except Exception:
            print(
                response.content
            )

        raise AssertionError(
            label
        )

    print(
        f"PASS: {label} "
        f"({response.status_code})"
    )


test_id = (
    uuid.uuid4()
    .hex[:12]
)

private_storage = (
    storages["private"]
)

public_storage = (
    storages["public"]
)


heading(
    "STAGE 33C.2 - KYC PRIVATE DOCUMENT TEST"
)


owner = User.objects.create_user(
    email=(
        f"stage33-kyc-owner-"
        f"{test_id}@example.com"
    ),
    password=(
        "Stage33-KYC-Test-123!"
    ),
)


catalog_user = (
    User.objects.create_user(
        email=(
            f"stage33-kyc-catalog-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-KYC-Test-123!"
        ),
    )
)


outsider = User.objects.create_user(
    email=(
        f"stage33-kyc-outsider-"
        f"{test_id}@example.com"
    ),
    password=(
        "Stage33-KYC-Test-123!"
    ),
)


vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 KYC Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Stage33 KYC "
        f"{test_id}"
    ),
    created_by=owner,
)


VendorMembership.objects.create(
    vendor=vendor,
    user=owner,
    role=(
        VendorMembership
        .Role
        .OWNER
    ),
    status=(
        VendorMembership
        .Status
        .ACTIVE
    ),
)


VendorMembership.objects.create(
    vendor=vendor,
    user=catalog_user,
    role=(
        VendorMembership
        .Role
        .CATALOG_MANAGER
    ),
    status=(
        VendorMembership
        .Status
        .ACTIVE
    ),
)


application = (
    VendorOnboardingApplication
    .objects
    .create(
        vendor=vendor,
        created_by=owner,
    )
)


outsider_vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Other KYC Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Other KYC "
        f"{test_id}"
    ),
    created_by=outsider,
)


VendorMembership.objects.create(
    vendor=outsider_vendor,
    user=outsider,
    role=(
        VendorMembership
        .Role
        .OWNER
    ),
    status=(
        VendorMembership
        .Status
        .ACTIVE
    ),
)


client = APIClient(
    HTTP_HOST="127.0.0.1"
)


base_url = (
    f"/api/v1/seller/"
    f"onboarding/"
    f"{application.id}/"
)


heading(
    "1. OWNER UPLOAD"
)


client.force_authenticate(
    user=owner
)


upload_response = client.post(
    f"{base_url}documents/",
    {
        "document_type": (
            "COMPANY_REGISTRATION"
        ),
        "file": make_png(
            "company-registration.png"
        ),
    },
    format="multipart",
)


assert_status(
    upload_response,
    201,
    "Owner uploads KYC document",
)


data = upload_response.json()


assert "storage_key" not in data
assert "url" not in data


document1 = (
    VendorVerificationDocument
    .objects
    .get(
        pk=data["id"]
    )
)


key1 = document1.storage_key


print(
    "Stored object:",
    key1,
)


assert (
    key1.startswith(
        "vendor-verification/"
    )
)


assert (
    "company-registration"
    not in key1.lower()
)


assert private_storage.exists(
    key1
)


assert not public_storage.exists(
    key1
)


print(
    "PASS: document stored only "
    "in mzansi-private"
)

print(
    "PASS: original filename not "
    "used in object key"
)

print(
    "PASS: API does not expose "
    "storage key"
)


heading(
    "2. CHECKSUM METADATA"
)


assert (
    document1.checksum_sha256
)

assert (
    len(
        document1.checksum_sha256
    )
    == 64
)


assert (
    document1.file_size_bytes
    > 0
)


print(
    "PASS: checksum stored"
)

print(
    "PASS: file size stored"
)


heading(
    "3. SIGNED DOWNLOAD"
)


download_response = client.get(
    (
        f"{base_url}"
        f"documents/"
        f"{document1.id}/"
        f"download/"
    )
)


assert_status(
    download_response,
    200,
    "Owner requests signed download",
)


download_data = (
    download_response.json()
)


signed_url = (
    download_data["url"]
)


assert (
    download_data[
        "expires_in"
    ]
    == 300
)


lower_url = signed_url.lower()


assert (
    "x-amz-signature="
    in lower_url
)

assert (
    "x-amz-expires=300"
    in lower_url
)


print(
    "PASS: five-minute "
    "signed URL generated"
)


with urlopen(
    signed_url,
    timeout=10,
) as result:
    payload = result.read()

    assert result.status == 200
    assert len(payload) > 0


print(
    "PASS: signed URL "
    "downloads private document"
)


heading(
    "4. DOCUMENT VERSIONING"
)


upload2_response = client.post(
    f"{base_url}documents/",
    {
        "document_type": (
            "COMPANY_REGISTRATION"
        ),
        "file": make_png(
            "replacement.png"
        ),
    },
    format="multipart",
)


assert_status(
    upload2_response,
    201,
    "Upload replacement document",
)


document2 = (
    VendorVerificationDocument
    .objects
    .get(
        pk=(
            upload2_response
            .json()["id"]
        )
    )
)


document1.refresh_from_db()


assert (
    document1.is_current
    is False
)

assert (
    document2.is_current
    is True
)


key2 = document2.storage_key


assert private_storage.exists(
    key1
)

assert private_storage.exists(
    key2
)


print(
    "PASS: previous version "
    "retained for history"
)

print(
    "PASS: replacement became "
    "current version"
)


heading(
    "5. CATALOG MANAGER BLOCKED"
)


client.force_authenticate(
    user=catalog_user
)


catalog_response = client.get(
    (
        f"{base_url}"
        f"documents/"
        f"{document2.id}/"
        f"download/"
    )
)


print(
    "Catalog manager status:",
    catalog_response.status_code,
)


assert (
    catalog_response.status_code
    in (
        403,
        404,
    )
)


print(
    "PASS: catalog manager "
    "cannot access KYC"
)


heading(
    "6. OTHER VENDOR BLOCKED"
)


client.force_authenticate(
    user=outsider
)


outsider_response = client.get(
    (
        f"{base_url}"
        f"documents/"
        f"{document2.id}/"
        f"download/"
    )
)


print(
    "Other vendor status:",
    outsider_response.status_code,
)


assert (
    outsider_response.status_code
    in (
        403,
        404,
    )
)


print(
    "PASS: other vendor cannot "
    "access KYC"
)


heading(
    "7. CLEAN UP"
)


private_storage.delete(
    key1
)

private_storage.delete(
    key2
)


application.delete()
vendor.delete()
outsider_vendor.delete()

owner.delete()
catalog_user.delete()
outsider.delete()


assert not private_storage.exists(
    key1
)

assert not private_storage.exists(
    key2
)


print(
    "Temporary KYC objects "
    "and database records removed."
)


heading(
    "STAGE 33C.2 PASSED"
)


print(
    "Private KYC upload         PASS"
)

print(
    "Opaque object key          PASS"
)

print(
    "SHA-256 metadata           PASS"
)

print(
    "No key leakage             PASS"
)

print(
    "5-minute signed download   PASS"
)

print(
    "Document versioning        PASS"
)

print(
    "Catalog manager denied     PASS"
)

print(
    "Cross-vendor access denied PASS"
)
import io
import uuid

from django.contrib.auth import (
    get_user_model,
)
from django.core.files.storage import (
    storages,
)

from PIL import Image

from rest_framework.test import APIClient

from apps.catalog.models import (
    Category,
)
from apps.offerings.models import (
    Offering,
    OfferingMedia,
)
from apps.stores.models import (
    Store,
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
    name="test.png",
):
    buffer = io.BytesIO()

    image = Image.new(
        "RGB",
        (20, 20),
    )

    image.save(
        buffer,
        format="PNG",
    )

    buffer.seek(0)
    buffer.name = name

    return buffer


def assert_status(
    response,
    expected,
    label,
):
    actual = response.status_code

    if actual != expected:
        print(
            f"\nFAILED: {label}"
        )

        print(
            "Expected:",
            expected,
        )

        print(
            "Actual:",
            actual,
        )

        try:
            print(
                "Response:",
                response.json(),
            )
        except Exception:
            print(
                "Response:",
                response.content,
            )

        raise AssertionError(
            f"{label} failed"
        )

    print(
        f"PASS: {label} "
        f"({actual})"
    )


test_id = uuid.uuid4().hex[:12]

owner_email = (
    f"stage33-owner-{test_id}"
    f"@example.com"
)

outsider_email = (
    f"stage33-outsider-{test_id}"
    f"@example.com"
)

category_slug = (
    f"stage33-category-{test_id}"
)

store_slug = (
    f"stage33-store-{test_id}"
)

outsider_store_slug = (
    f"stage33-other-store-{test_id}"
)

offering_slug = (
    f"stage33-offering-{test_id}"
)


heading(
    "STAGE 33B.3 - MEDIA INTEGRATION TEST"
)


public_storage = storages[
    "public"
]

private_storage = storages[
    "private"
]


print(
    "Public bucket:",
    public_storage.bucket_name,
)

print(
    "Private bucket:",
    private_storage.bucket_name,
)


assert (
    public_storage.bucket_name
    == "mzansi-public"
)

assert (
    private_storage.bucket_name
    == "mzansi-private"
)


heading(
    "1. CREATE TEST DATA"
)


owner = User.objects.create_user(
    email=owner_email,
    password="Stage33-Test-Password-123!",
)

outsider = (
    User.objects.create_user(
        email=outsider_email,
        password=(
            "Stage33-Test-Password-123!"
        ),
    )
)


category = Category.objects.create(
    name=(
        f"Stage 33 Test "
        f"{test_id}"
    ),
    slug=category_slug,
    is_active=True,
)


vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Stage33 Vendor "
        f"{test_id}"
    ),
    status=Vendor.Status.ACTIVE,
    verification_status=(
        Vendor
        .VerificationStatus
        .VERIFIED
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


store = Store.objects.create(
    vendor=vendor,
    name=(
        f"Stage 33 Store "
        f"{test_id}"
    ),
    slug=store_slug,
    status=Store.Status.ACTIVE,
    created_by=owner,
)


offering = Offering.objects.create(
    store=store,
    category=category,
    offering_type=(
        Offering
        .OfferingType
        .PHYSICAL_PRODUCT
    ),
    pricing_type=(
        Offering
        .PricingType
        .FIXED
    ),
    title=(
        f"Stage 33 Product "
        f"{test_id}"
    ),
    slug=offering_slug,
    base_price="999.99",
    currency="ZAR",
    status=Offering.Status.ACTIVE,
    moderation_status=(
        Offering
        .ModerationStatus
        .APPROVED
    ),
    created_by=owner,
)


outsider_vendor = (
    Vendor.objects.create(
        legal_name=(
            f"Other Vendor "
            f"{test_id}"
        ),
        trading_name=(
            f"Other Vendor "
            f"{test_id}"
        ),
        status=(
            Vendor.Status.ACTIVE
        ),
        verification_status=(
            Vendor
            .VerificationStatus
            .VERIFIED
        ),
        created_by=outsider,
    )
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


outsider_store = (
    Store.objects.create(
        vendor=outsider_vendor,
        name=(
            f"Other Store "
            f"{test_id}"
        ),
        slug=outsider_store_slug,
        status=Store.Status.ACTIVE,
        created_by=outsider,
    )
)


print(
    "Owner:",
    owner.email,
)

print(
    "Vendor:",
    vendor.id,
)

print(
    "Store:",
    store.id,
)

print(
    "Offering:",
    offering.id,
)

print(
    "Outsider:",
    outsider.email,
)


client = APIClient(
    HTTP_HOST="127.0.0.1"
)

client.force_authenticate(
    user=owner
)


store_base = (
    f"/api/v1/seller/"
    f"stores/{store.id}/"
)

offering_base = (
    f"/api/v1/seller/"
    f"offerings/{offering.id}/"
)


heading(
    "2. UPLOAD STORE LOGO"
)


logo_response = client.post(
    f"{store_base}logo/",
    {
        "file": make_png(
            "company-logo.png"
        ),
    },
    format="multipart",
)

assert_status(
    logo_response,
    200,
    "Upload store logo",
)


store.refresh_from_db()

assert store.logo

logo_name = store.logo.name

print(
    "Logo object:",
    logo_name,
)

assert public_storage.exists(
    logo_name
)

print(
    "PASS: logo exists in "
    "mzansi-public"
)


heading(
    "3. UPLOAD STORE BANNER"
)


banner_response = client.post(
    f"{store_base}banner/",
    {
        "file": make_png(
            "store-banner.png"
        ),
    },
    format="multipart",
)

assert_status(
    banner_response,
    200,
    "Upload store banner",
)


store.refresh_from_db()

assert store.banner

banner_name = (
    store.banner.name
)

print(
    "Banner object:",
    banner_name,
)

assert public_storage.exists(
    banner_name
)

print(
    "PASS: banner exists in "
    "mzansi-public"
)


heading(
    "4. UPLOAD FIRST OFFERING IMAGE"
)


media1_response = client.post(
    f"{offering_base}media/",
    {
        "file": make_png(
            "front-view.png"
        ),
        "media_type": "IMAGE",
        "alt_text": (
            "Front view"
        ),
        "sort_order": 0,
        "is_primary": False,
    },
    format="multipart",
)

assert_status(
    media1_response,
    201,
    "Upload first offering image",
)


media1_data = (
    media1_response.json()
)

media1_id = (
    media1_data["id"]
)

media1 = (
    OfferingMedia.objects.get(
        pk=media1_id
    )
)

print(
    "Media 1:",
    media1.id,
)

print(
    "Object:",
    media1.file.name,
)

print(
    "Primary:",
    media1.is_primary,
)


assert media1.is_primary is True

assert public_storage.exists(
    media1.file.name
)

media1_name = (
    media1.file.name
)

print(
    "PASS: first media "
    "automatically became primary"
)


heading(
    "5. UPLOAD SECOND OFFERING IMAGE"
)


media2_response = client.post(
    f"{offering_base}media/",
    {
        "file": make_png(
            "side-view.png"
        ),
        "media_type": "IMAGE",
        "alt_text": (
            "Side view"
        ),
        "sort_order": 10,
        "is_primary": False,
    },
    format="multipart",
)

assert_status(
    media2_response,
    201,
    "Upload second offering image",
)


media2_data = (
    media2_response.json()
)

media2_id = (
    media2_data["id"]
)

media2 = (
    OfferingMedia.objects.get(
        pk=media2_id
    )
)

media2_name = (
    media2.file.name
)


assert media2.is_primary is False

assert public_storage.exists(
    media2_name
)

print(
    "Media 2:",
    media2.id,
)

print(
    "Object:",
    media2_name,
)


heading(
    "6. CHANGE PRIMARY IMAGE"
)


primary_response = client.post(
    (
        f"{offering_base}"
        f"media/{media2.id}/"
        f"primary/"
    ),
    {},
    format="json",
)

assert_status(
    primary_response,
    200,
    "Set second image primary",
)


media1.refresh_from_db()
media2.refresh_from_db()


assert media1.is_primary is False
assert media2.is_primary is True


primary_count = (
    OfferingMedia.objects
    .filter(
        offering=offering,
        is_primary=True,
    )
    .count()
)


assert primary_count == 1


print(
    "PASS: exactly one "
    "primary image exists"
)


heading(
    "7. REORDER MEDIA"
)


reorder_response = client.patch(
    (
        f"{offering_base}"
        f"media-order/"
    ),
    {
        "items": [
            {
                "id": str(
                    media1.id
                ),
                "sort_order": 20,
            },
            {
                "id": str(
                    media2.id
                ),
                "sort_order": 5,
            },
        ],
    },
    format="json",
)

assert_status(
    reorder_response,
    200,
    "Reorder offering media",
)


media1.refresh_from_db()
media2.refresh_from_db()


assert media1.sort_order == 20
assert media2.sort_order == 5


ordered_ids = list(
    OfferingMedia.objects
    .filter(
        offering=offering
    )
    .order_by(
        "sort_order",
        "created_at",
    )
    .values_list(
        "id",
        flat=True,
    )
)


assert ordered_ids[0] == (
    media2.id
)


print(
    "PASS: media order "
    "was updated"
)


heading(
    "8. LIST SELLER MEDIA"
)


list_response = client.get(
    f"{offering_base}media/"
)

assert_status(
    list_response,
    200,
    "List seller offering media",
)


list_data = list_response.json()

assert len(list_data) == 2


print(
    "Returned media:",
    len(list_data),
)


for item in list_data:
    print(
        item["id"],
        item["is_primary"],
        item["sort_order"],
        item["file"],
    )


heading(
    "9. MEDIA TYPE VALIDATION"
)


invalid_response = client.post(
    f"{offering_base}media/",
    {
        "file": make_png(
    "wrong-file.png"
),
        "media_type": "VIDEO",
    },
    format="multipart",
)


print(
    "Invalid mismatch status:",
    invalid_response.status_code,
)

assert (
    invalid_response.status_code
    in (
        400,
        415,
    )
)

print(
    "PASS: invalid media "
    "was rejected"
)


heading(
    "10. CROSS-VENDOR SECURITY"
)


client.force_authenticate(
    user=outsider
)


cross_vendor_response = client.post(
    f"{offering_base}media/",
    {
        "file": make_png(
            "attack.png"
        ),
        "media_type": "IMAGE",
    },
    format="multipart",
)


print(
    "Cross-vendor status:",
    cross_vendor_response.status_code,
)


assert (
    cross_vendor_response.status_code
    in (
        403,
        404,
    )
)


print(
    "PASS: Vendor B cannot "
    "modify Vendor A's offering"
)


client.force_authenticate(
    user=owner
)


heading(
    "11. DELETE NON-PRIMARY MEDIA"
)


delete_response = client.delete(
    (
        f"{offering_base}"
        f"media/{media1.id}/"
    )
)

assert_status(
    delete_response,
    204,
    "Delete first media",
)


assert not (
    OfferingMedia.objects
    .filter(
        pk=media1.id
    )
    .exists()
)


assert not public_storage.exists(
    media1_name
)


print(
    "PASS: media database row "
    "and S3 object were removed"
)


heading(
    "12. DELETE PRIMARY MEDIA"
)


delete_primary_response = (
    client.delete(
        (
            f"{offering_base}"
            f"media/{media2.id}/"
        )
    )
)

assert_status(
    delete_primary_response,
    204,
    "Delete primary media",
)


assert not (
    OfferingMedia.objects
    .filter(
        pk=media2.id
    )
    .exists()
)


assert not public_storage.exists(
    media2_name
)


print(
    "PASS: primary media "
    "was removed safely"
)


heading(
    "13. DELETE STORE LOGO"
)


delete_logo_response = (
    client.delete(
        f"{store_base}logo/"
    )
)

assert_status(
    delete_logo_response,
    200,
    "Delete store logo",
)


store.refresh_from_db()

assert not store.logo

assert not public_storage.exists(
    logo_name
)


print(
    "PASS: logo database "
    "reference and object deleted"
)


heading(
    "14. DELETE STORE BANNER"
)


delete_banner_response = (
    client.delete(
        f"{store_base}banner/"
    )
)

assert_status(
    delete_banner_response,
    200,
    "Delete store banner",
)


store.refresh_from_db()

assert not store.banner

assert not public_storage.exists(
    banner_name
)


print(
    "PASS: banner database "
    "reference and object deleted"
)


heading(
    "15. CLEAN UP TEST DATA"
)


offering.delete()
store.delete()
outsider_store.delete()

vendor.delete()
outsider_vendor.delete()

category.delete()

owner.delete()
outsider.delete()


print(
    "Temporary database "
    "records deleted."
)


heading(
    "STAGE 33B.3 PASSED"
)


print(
    "Seller media API:"
)

print(
    "  Store logo         PASS"
)

print(
    "  Store banner       PASS"
)

print(
    "  Offering upload    PASS"
)

print(
    "  Primary selection  PASS"
)

print(
    "  Media ordering     PASS"
)

print(
    "  Media listing      PASS"
)

print(
    "  Media deletion     PASS"
)

print(
    "  S3 cleanup         PASS"
)

print(
    "  Cross-vendor block PASS"
)

print()
print(
    "Public object storage "
    "integration is working."
)

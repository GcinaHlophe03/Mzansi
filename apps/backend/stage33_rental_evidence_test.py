import io
import uuid
from datetime import timedelta
from decimal import Decimal
from urllib.request import urlopen

from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)
from django.db import models
from django.utils import timezone

from PIL import Image

from rest_framework.test import APIClient

from apps.catalog.models import Category
from apps.offerings.models import Offering
from apps.rentals.models import (
    RentalConditionEvidence,
    RentalOffering,
    RentalReservation,
    RentalUnit,
)
from apps.stores.models import Store
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


User = get_user_model()


def heading(text):
    print()
    print("=" * 72)
    print(text)
    print("=" * 72)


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


def make_png(name):
    buffer = io.BytesIO()

    image = Image.new(
        "RGB",
        (64, 64),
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


def make_fake_png():
    return SimpleUploadedFile(
        name="fake-damage.png",
        content=(
            b"<html>"
            b"definitely not an image"
            b"</html>"
        ),
        content_type="image/png",
    )


def create_model_fixture(
    model_class,
    **supplied,
):
    """
    Create a fixture while respecting the actual
    RentalOffering/RentalUnit model fields.

    Required primitive fields not explicitly supplied
    receive safe temporary values.
    """

    values = dict(
        supplied
    )

    for field in (
        model_class
        ._meta
        .concrete_fields
    ):
        if field.name in values:
            continue

        if field.primary_key:
            continue

        if getattr(
            field,
            "auto_now",
            False,
        ):
            continue

        if getattr(
            field,
            "auto_now_add",
            False,
        ):
            continue

        if field.has_default():
            continue

        if field.null:
            continue

        if field.is_relation:
            raise RuntimeError(
                (
                    f"{model_class.__name__} "
                    "has an unexpected required "
                    "relation: "
                    f"{field.name}"
                )
            )

        if field.choices:
            values[
                field.name
            ] = (
                field.choices[0][0]
            )

        elif isinstance(
            field,
            models.BooleanField,
        ):
            values[
                field.name
            ] = False

        elif isinstance(
            field,
            (
                models.CharField,
                models.TextField,
            ),
        ):
            values[
                field.name
            ] = ""

        elif isinstance(
            field,
            models.DecimalField,
        ):
            values[
                field.name
            ] = Decimal(
                "100.00"
            )

        elif isinstance(
            field,
            models.IntegerField,
        ):
            values[
                field.name
            ] = 1

        elif isinstance(
            field,
            models.FloatField,
        ):
            values[
                field.name
            ] = 1.0

        elif isinstance(
            field,
            models.JSONField,
        ):
            values[
                field.name
            ] = {}

        elif isinstance(
            field,
            models.DateTimeField,
        ):
            values[
                field.name
            ] = timezone.now()

        elif isinstance(
            field,
            models.DateField,
        ):
            values[
                field.name
            ] = timezone.localdate()

        elif isinstance(
            field,
            models.DurationField,
        ):
            values[
                field.name
            ] = timedelta(
                hours=1
            )

        else:
            raise RuntimeError(
                (
                    "Test fixture cannot "
                    f"populate {field.name} "
                    f"({field.__class__.__name__}) "
                    f"on {model_class.__name__}."
                )
            )

    return model_class.objects.create(
        **values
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
    "STAGE 33C.4B - RENTAL EVIDENCE SECURITY TEST"
)


heading(
    "1. CREATE RENTAL FIXTURE"
)


fixture_owner = (
    User.objects.create_user(
        email=(
            f"stage33-rental-owner-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Rental-Test-123!"
        ),
    )
)


vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Rental Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Stage33 Rental "
        f"{test_id}"
    ),
    created_by=fixture_owner,
)


category = Category.objects.create(
    name=(
        f"Stage 33 Rental Category "
        f"{test_id}"
    ),
    slug=(
        f"stage33-rental-category-"
        f"{test_id}"
    ),
    is_active=True,
)


store = Store.objects.create(
    vendor=vendor,
    name=(
        f"Stage 33 Rental Store "
        f"{test_id}"
    ),
    slug=(
        f"stage33-rental-store-"
        f"{test_id}"
    ),
    status=(
        Store.Status.ACTIVE
    ),
    created_by=fixture_owner,
)


offering = Offering.objects.create(
    store=store,
    category=category,
    offering_type=(
        Offering
        .OfferingType
        .RENTAL
    ),
    title=(
        f"Stage 33 Rental "
        f"{test_id}"
    ),
    slug=(
        f"stage33-rental-"
        f"{test_id}"
    ),
    short_description=(
        "Temporary rental evidence test."
    ),
    description=(
        "Temporary rental used only "
        "for Stage 33C.4B."
    ),
    pricing_type=(
        Offering
        .PricingType
        .FIXED
    ),
    base_price=(
        Decimal("500.00")
    ),
    currency="ZAR",
    status=(
        Offering.Status.ACTIVE
    ),
    moderation_status=(
        Offering
        .ModerationStatus
        .APPROVED
    ),
    created_by=fixture_owner,
)


rental = create_model_fixture(
    RentalOffering,
    offering=offering,
)


unit = create_model_fixture(
    RentalUnit,
    rental=rental,
    code=(
        f"ST33-{test_id}"
    ),
)


print(
    "Vendor:",
    vendor.id,
)

print(
    "Offering:",
    offering.id,
)

print(
    "Rental:",
    rental.id,
)

print(
    "Unit:",
    unit.id,
)


heading(
    "2. CREATE USERS AND RESERVATION"
)


customer = User.objects.create_user(
    email=(
        f"stage33-rental-customer-"
        f"{test_id}@example.com"
    ),
    password=(
        "Stage33-Rental-Test-123!"
    ),
)


other_customer = (
    User.objects.create_user(
        email=(
            f"stage33-rental-other-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Rental-Test-123!"
        ),
    )
)


order_manager = (
    User.objects.create_user(
        email=(
            f"stage33-rental-manager-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Rental-Test-123!"
        ),
    )
)


catalog_manager = (
    User.objects.create_user(
        email=(
            f"stage33-rental-catalog-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Rental-Test-123!"
        ),
    )
)


other_vendor_user = (
    User.objects.create_user(
        email=(
            f"stage33-rental-other-vendor-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Rental-Test-123!"
        ),
    )
)


VendorMembership.objects.create(
    vendor=vendor,
    user=order_manager,
    role=(
        VendorMembership
        .Role
        .ORDER_MANAGER
    ),
    status=(
        VendorMembership
        .Status
        .ACTIVE
    ),
)


VendorMembership.objects.create(
    vendor=vendor,
    user=catalog_manager,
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


other_vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Other Rental Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Other Rental "
        f"{test_id}"
    ),
    created_by=other_vendor_user,
)


VendorMembership.objects.create(
    vendor=other_vendor,
    user=other_vendor_user,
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


start_at = (
    timezone.now()
    + timedelta(days=1)
)

end_at = (
    start_at
    + timedelta(days=1)
)


deposit = getattr(
    rental,
    "security_deposit",
    Decimal("100.00"),
)

if deposit is None:
    deposit = Decimal(
        "0.00"
    )


reservation = (
    RentalReservation.objects.create(
        rental=rental,
        unit=unit,
        customer=customer,
        start_at=start_at,
        end_at=end_at,
        pricing_unit=(
            rental.pricing_unit
        ),
        billable_units=1,
        rental_amount=(
            Decimal("500.00")
        ),
        deposit_amount=deposit,
        total_due=(
            Decimal("500.00")
            + deposit
        ),
        currency="ZAR",
        status=(
            RentalReservation
            .Status
            .CONFIRMED
        ),
    )
)


print(
    "Reservation:",
    reservation.id,
)


customer_base = (
    "/api/v1/rentals/"
    "reservations/"
    f"{reservation.id}/"
    "evidence/"
)


seller_base = (
    "/api/v1/seller/"
    "rentals/reservations/"
    f"{reservation.id}/"
    "evidence/"
)


client = APIClient(
    HTTP_HOST="127.0.0.1"
)


heading(
    "3. CUSTOMER PRE-RENTAL UPLOAD"
)


client.force_authenticate(
    user=customer
)


upload_response = client.post(
    customer_base,
    {
        "evidence_type": (
            "PRE_RENTAL"
        ),
        "file": make_png(
            (
                "customer-car-"
                "before-rental.png"
            )
        ),
        "note": (
            "Condition before collection."
        ),
    },
    format="multipart",
)


assert_status(
    upload_response,
    201,
    (
        "Customer uploads "
        "pre-rental evidence"
    ),
)


upload_data = (
    upload_response.json()
)


assert "file" not in upload_data
assert "url" not in upload_data
assert (
    "storage_key"
    not in upload_data
)


customer_evidence = (
    RentalConditionEvidence
    .objects
    .get(
        pk=upload_data["id"]
    )
)


customer_key = (
    customer_evidence.file.name
)


assert customer_key.startswith(
    (
        "rental-evidence/"
        f"{reservation.id}/"
    )
)


assert (
    "customer-car-before-rental"
    not in customer_key.lower()
)


assert private_storage.exists(
    customer_key
)


assert not public_storage.exists(
    customer_key
)


assert (
    customer_evidence.uploaded_as
    ==
    RentalConditionEvidence
    .UploadedAs
    .CUSTOMER
)


print(
    "PASS: evidence stored "
    "only in private bucket"
)

print(
    "PASS: opaque object key"
)

print(
    "PASS: customer actor "
    "recorded correctly"
)

print(
    "PASS: no private URL leaked"
)


heading(
    "4. CUSTOMER LIST"
)


list_response = client.get(
    customer_base
)


assert_status(
    list_response,
    200,
    "Customer lists rental evidence",
)


list_data = (
    list_response.json()
)


assert len(list_data) == 1

assert (
    list_data[0]["id"]
    ==
    str(customer_evidence.id)
)

assert "file" not in list_data[0]
assert "url" not in list_data[0]


print(
    "PASS: ordinary evidence "
    "response contains metadata only"
)


heading(
    "5. CUSTOMER SIGNED DOWNLOAD"
)


download_response = client.get(
    (
        f"{customer_base}"
        f"{customer_evidence.id}/"
        "download/"
    )
)


assert_status(
    download_response,
    200,
    (
        "Customer requests "
        "signed evidence URL"
    ),
)


download_data = (
    download_response.json()
)


assert (
    download_data[
        "expires_in"
    ]
    == 300
)


signed_url = (
    download_data["url"]
)


lower_url = (
    signed_url.lower()
)


assert (
    "x-amz-signature="
    in lower_url
)

assert (
    "x-amz-expires=300"
    in lower_url
)


with urlopen(
    signed_url,
    timeout=10,
) as result:
    payload = result.read()

    assert result.status == 200
    assert len(payload) > 0


print(
    "PASS: customer received "
    "5-minute signed URL"
)

print(
    "PASS: signed URL downloads "
    "private evidence"
)


heading(
    "6. VENDOR ORDER MANAGER ACCESS"
)


client.force_authenticate(
    user=order_manager
)


seller_list = client.get(
    seller_base
)


assert_status(
    seller_list,
    200,
    (
        "Order manager lists "
        "rental evidence"
    ),
)


assert (
    len(
        seller_list.json()
    )
    == 1
)


seller_download = client.get(
    (
        f"{seller_base}"
        f"{customer_evidence.id}/"
        "download/"
    )
)


assert_status(
    seller_download,
    200,
    (
        "Order manager downloads "
        "customer evidence"
    ),
)


assert (
    "x-amz-signature="
    in (
        seller_download
        .json()["url"]
        .lower()
    )
)


print(
    "PASS: authorized vendor "
    "operations access works"
)


heading(
    "7. VENDOR DAMAGE EVIDENCE UPLOAD"
)


vendor_upload = client.post(
    seller_base,
    {
        "evidence_type": (
            "DAMAGE"
        ),
        "file": make_png(
            "returned-with-damage.png"
        ),
        "note": (
            "Scratch found after return."
        ),
    },
    format="multipart",
)


assert_status(
    vendor_upload,
    201,
    (
        "Order manager uploads "
        "damage evidence"
    ),
)


vendor_evidence = (
    RentalConditionEvidence
    .objects
    .get(
        pk=(
            vendor_upload
            .json()["id"]
        )
    )
)


vendor_key = (
    vendor_evidence.file.name
)


assert (
    vendor_evidence.uploaded_as
    ==
    RentalConditionEvidence
    .UploadedAs
    .VENDOR
)


assert private_storage.exists(
    vendor_key
)


assert not public_storage.exists(
    vendor_key
)


print(
    "PASS: vendor evidence "
    "stored privately"
)

print(
    "PASS: vendor actor "
    "recorded correctly"
)


heading(
    "8. CUSTOMER SEES VENDOR EVIDENCE"
)


client.force_authenticate(
    user=customer
)


customer_list_again = client.get(
    customer_base
)


assert_status(
    customer_list_again,
    200,
    (
        "Customer sees reservation "
        "evidence history"
    ),
)


ids = {
    item["id"]
    for item
    in customer_list_again.json()
}


assert str(
    customer_evidence.id
) in ids

assert str(
    vendor_evidence.id
) in ids


print(
    "PASS: both parties share "
    "the reservation evidence record"
)


heading(
    "9. CATALOG MANAGER BLOCKED"
)


client.force_authenticate(
    user=catalog_manager
)


catalog_list = client.get(
    seller_base
)


assert_status(
    catalog_list,
    403,
    (
        "Catalog manager denied "
        "rental evidence"
    ),
)


catalog_download = client.get(
    (
        f"{seller_base}"
        f"{customer_evidence.id}/"
        "download/"
    )
)


assert_status(
    catalog_download,
    403,
    (
        "Catalog manager denied "
        "signed download"
    ),
)


heading(
    "10. UNRELATED CUSTOMER BLOCKED"
)


client.force_authenticate(
    user=other_customer
)


other_customer_list = client.get(
    customer_base
)


assert_status(
    other_customer_list,
    404,
    (
        "Unrelated customer cannot "
        "view rental evidence"
    ),
)


other_customer_download = (
    client.get(
        (
            f"{customer_base}"
            f"{customer_evidence.id}/"
            "download/"
        )
    )
)


assert_status(
    other_customer_download,
    404,
    (
        "Unrelated customer cannot "
        "download rental evidence"
    ),
)


heading(
    "11. OTHER VENDOR BLOCKED"
)


client.force_authenticate(
    user=other_vendor_user
)


other_vendor_list = client.get(
    seller_base
)


assert_status(
    other_vendor_list,
    404,
    (
        "Different vendor cannot "
        "view rental evidence"
    ),
)


other_vendor_download = (
    client.get(
        (
            f"{seller_base}"
            f"{customer_evidence.id}/"
            "download/"
        )
    )
)


assert_status(
    other_vendor_download,
    404,
    (
        "Different vendor cannot "
        "download rental evidence"
    ),
)


heading(
    "12. FAKE IMAGE REJECTED"
)


client.force_authenticate(
    user=customer
)


fake_response = client.post(
    customer_base,
    {
        "evidence_type": (
            "DAMAGE"
        ),
        "file": make_fake_png(),
        "note": (
            "Should not be accepted."
        ),
    },
    format="multipart",
)


assert_status(
    fake_response,
    400,
    "Fake PNG rejected",
)


print(
    "PASS: image extension alone "
    "is not trusted"
)


heading(
    "13. CANCELLED RENTAL UPLOAD BLOCKED"
)


reservation.status = (
    RentalReservation
    .Status
    .CANCELLED
)

reservation.save(
    update_fields=[
        "status",
        "updated_at",
    ]
)


cancelled_response = client.post(
    customer_base,
    {
        "evidence_type": (
            "POST_RENTAL"
        ),
        "file": make_png(
            "cancelled-rental.png"
        ),
    },
    format="multipart",
)


assert_status(
    cancelled_response,
    400,
    (
        "Cancelled rental "
        "upload denied"
    ),
)


print(
    "PASS: invalid rental state "
    "cannot receive evidence"
)


heading(
    "14. CLEAN UP"
)


keys = [
    customer_key,
    vendor_key,
]


for evidence in (
    RentalConditionEvidence
    .objects
    .filter(
        reservation=reservation
    )
):
    if evidence.file:
        try:
            evidence.file.storage.delete(
                evidence.file.name
            )
        except Exception:
            pass


RentalConditionEvidence.objects.filter(
    reservation=reservation
).delete()


reservation.delete()
unit.delete()
rental.delete()
offering.delete()
store.delete()
category.delete()


VendorMembership.objects.filter(
    user__in=[
        order_manager,
        catalog_manager,
        other_vendor_user,
    ]
).delete()


vendor.delete()
other_vendor.delete()


customer.delete()
other_customer.delete()
order_manager.delete()
catalog_manager.delete()
other_vendor_user.delete()
fixture_owner.delete()


for key in keys:
    assert not private_storage.exists(
        key
    )


print(
    "Temporary database records "
    "and private objects removed."
)


heading(
    "STAGE 33C.4B PASSED"
)


print(
    "Customer evidence upload       PASS"
)

print(
    "Vendor evidence upload         PASS"
)

print(
    "Opaque private keys            PASS"
)

print(
    "Private bucket isolation       PASS"
)

print(
    "No file URL leakage            PASS"
)

print(
    "Customer signed download       PASS"
)

print(
    "Vendor signed download         PASS"
)

print(
    "Catalog manager denied         PASS"
)

print(
    "Unrelated customer denied      PASS"
)

print(
    "Cross-vendor access denied     PASS"
)

print(
    "Image content validation       PASS"
)

print(
    "Cancelled rental upload denied PASS"
)
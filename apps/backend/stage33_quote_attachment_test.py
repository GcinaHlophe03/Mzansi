import io
import uuid
from urllib.request import urlopen

from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)

from datetime import timedelta
from decimal import Decimal

from django.db import models
from django.utils import timezone

from apps.catalog.models import Category
from apps.stores.models import Store
from django.db.models import Q

from PIL import Image

from rest_framework.test import APIClient

from apps.offerings.models import Offering
from apps.quotes.models import (
    QuoteRequest,
    QuoteRequestAttachment,
)
from apps.quotes.services.quote_service import (
    create_quote_request,
)
from apps.service_offerings.models import Service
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
        (48, 48),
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
        name="fake-image.png",
        content=(
            b"<html>"
            b"this is not an image"
            b"</html>"
        ),
        content_type="image/png",
    )

def create_test_service(
    *,
    offering,
):
    """
    Build a Service fixture using the real model definition.

    This avoids hard-coding every Service field while still
    satisfying required fields that do not have defaults.
    """

    values = {
        "offering": offering,
    }

    for field in (
        Service._meta.concrete_fields
    ):
        if field.primary_key:
            continue

        if field.name == "offering":
            continue

        if (
            field.name
            == "accepts_quote_requests"
        ):
            values[
                field.name
            ] = True
            continue

        if field.has_default():
            continue

        if field.null:
            continue

        if field.auto_created:
            continue

        if field.is_relation:
            raise RuntimeError(
                (
                    "The Service model has another "
                    "required relation that the test "
                    "does not know how to create: "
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
                "1.00"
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
                minutes=30
            )

        elif isinstance(
            field,
            models.JSONField,
        ):
            values[
                field.name
            ] = {}

        else:
            raise RuntimeError(
                (
                    "The Service fixture does not "
                    "know how to populate required "
                    f"field '{field.name}' "
                    f"({field.__class__.__name__})."
                )
            )

    return Service.objects.create(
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
    "STAGE 33C.3B - QUOTE ATTACHMENT SECURITY TEST"
)


heading(
    "1. CREATE TEMPORARY SERVICE FIXTURE"
)


fixture_owner = (
    User.objects.create_user(
        email=(
            f"stage33-quote-fixture-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Quote-Test-123!"
        ),
    )
)


vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Quote Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Stage33 Quote "
        f"{test_id}"
    ),
    created_by=fixture_owner,
)


category = Category.objects.create(
    name=(
        f"Stage 33 Quote Category "
        f"{test_id}"
    ),
    slug=(
        f"stage33-quote-category-"
        f"{test_id}"
    ),
    is_active=True,
)


store = Store.objects.create(
    vendor=vendor,
    name=(
        f"Stage 33 Quote Store "
        f"{test_id}"
    ),
    slug=(
        f"stage33-quote-store-"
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
        .SERVICE
    ),
    title=(
        f"Stage 33 Quote Service "
        f"{test_id}"
    ),
    slug=(
        f"stage33-quote-service-"
        f"{test_id}"
    ),
    short_description=(
        "Temporary quote attachment test."
    ),
    description=(
        "Temporary service used only "
        "for Stage 33C.3B."
    ),
    pricing_type=(
        Offering
        .PricingType
        .QUOTE_REQUIRED
    ),
    base_price=None,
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


service = create_test_service(
    offering=offering
)


print(
    "Temporary Vendor:",
    vendor.id,
)

print(
    "Temporary Store:",
    store.id,
)

print(
    "Temporary Offering:",
    offering.id,
)

print(
    "Temporary Service:",
    service.id,
)


assert (
    service.accepts_quote_requests
    is True
)


print(
    "PASS: self-contained "
    "quote-capable Service created"
)

heading(
    "2. CREATE TEST USERS"
)


customer = User.objects.create_user(
    email=(
        f"stage33-quote-customer-"
        f"{test_id}@example.com"
    ),
    password=(
        "Stage33-Quote-Test-123!"
    ),
)


other_customer = (
    User.objects.create_user(
        email=(
            f"stage33-quote-other-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Quote-Test-123!"
        ),
    )
)


order_manager = (
    User.objects.create_user(
        email=(
            f"stage33-quote-manager-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Quote-Test-123!"
        ),
    )
)


catalog_manager = (
    User.objects.create_user(
        email=(
            f"stage33-quote-catalog-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Quote-Test-123!"
        ),
    )
)


other_vendor_user = (
    User.objects.create_user(
        email=(
            f"stage33-quote-vendor-"
            f"{test_id}@example.com"
        ),
        password=(
            "Stage33-Quote-Test-123!"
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
        f"Stage 33 Quote Other Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Quote Other "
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


print(
    "Test users created."
)


heading(
    "3. CREATE QUOTE REQUEST"
)


quote_request = (
    create_quote_request(
        service=service,
        customer=customer,
        description=(
            "Stage 33 private attachment "
            "integration test."
        ),
    )
)


print(
    "Quote request:",
    quote_request.id,
)


customer_base = (
    "/api/v1/quotes/requests/"
    f"{quote_request.id}/"
    "attachments/"
)


seller_base = (
    "/api/v1/seller/quotes/requests/"
    f"{quote_request.id}/"
    "attachments/"
)


client = APIClient(
    HTTP_HOST="127.0.0.1"
)


heading(
    "4. CUSTOMER UPLOAD"
)


client.force_authenticate(
    user=customer
)


upload_response = client.post(
    customer_base,
    {
        "file": make_png(
            "my-broken-kitchen-photo.png"
        ),
    },
    format="multipart",
)


assert_status(
    upload_response,
    201,
    "Customer uploads quote attachment",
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


attachment = (
    QuoteRequestAttachment
    .objects
    .get(
        pk=upload_data["id"]
    )
)


object_key = (
    attachment.file.name
)


print(
    "Stored object:",
    object_key,
)


assert object_key.startswith(
    (
        "quote-attachments/"
        f"{quote_request.id}/"
    )
)


assert (
    "my-broken-kitchen-photo"
    not in object_key.lower()
)


assert private_storage.exists(
    object_key
)


assert not public_storage.exists(
    object_key
)


print(
    "PASS: attachment stored "
    "in mzansi-private"
)

print(
    "PASS: opaque object key"
)

print(
    "PASS: no storage URL/key "
    "leaked by upload response"
)


heading(
    "5. CUSTOMER LIST"
)


list_response = client.get(
    customer_base
)


assert_status(
    list_response,
    200,
    "Customer lists own attachments",
)


list_data = (
    list_response.json()
)


assert len(list_data) == 1

assert (
    list_data[0]["id"]
    == str(attachment.id)
)

assert "file" not in list_data[0]
assert "url" not in list_data[0]


print(
    "PASS: metadata returned "
    "without private URL"
)


heading(
    "6. CUSTOMER SIGNED DOWNLOAD"
)


customer_download = (
    client.get(
        (
            f"{customer_base}"
            f"{attachment.id}/"
            "download/"
        )
    )
)


assert_status(
    customer_download,
    200,
    "Customer requests signed URL",
)


customer_url = (
    customer_download
    .json()["url"]
)


assert (
    customer_download
    .json()["expires_in"]
    == 300
)


lower_url = (
    customer_url.lower()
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
    customer_url,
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
    "private object"
)


heading(
    "7. ORDER MANAGER ACCESS"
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
    "Order manager lists attachment",
)


seller_data = (
    seller_list.json()
)


assert len(seller_data) == 1

assert (
    seller_data[0]["id"]
    == str(attachment.id)
)


seller_download = client.get(
    (
        f"{seller_base}"
        f"{attachment.id}/"
        "download/"
    )
)


assert_status(
    seller_download,
    200,
    (
        "Order manager requests "
        "signed attachment URL"
    ),
)


seller_url = (
    seller_download
    .json()["url"]
)


assert (
    "x-amz-signature="
    in seller_url.lower()
)


print(
    "PASS: authorized vendor "
    "operations staff has access"
)


heading(
    "8. CATALOG MANAGER BLOCKED"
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
        "quote attachment access"
    ),
)


catalog_download = client.get(
    (
        f"{seller_base}"
        f"{attachment.id}/"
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
    "9. UNRELATED CUSTOMER BLOCKED"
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
        "list attachments"
    ),
)


other_customer_download = (
    client.get(
        (
            f"{customer_base}"
            f"{attachment.id}/"
            "download/"
        )
    )
)


assert_status(
    other_customer_download,
    404,
    (
        "Unrelated customer cannot "
        "download attachment"
    ),
)


heading(
    "10. OTHER VENDOR BLOCKED"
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
        "list quote attachments"
    ),
)


other_vendor_download = (
    client.get(
        (
            f"{seller_base}"
            f"{attachment.id}/"
            "download/"
        )
    )
)


assert_status(
    other_vendor_download,
    404,
    (
        "Different vendor cannot "
        "download attachment"
    ),
)


heading(
    "11. FAKE IMAGE REJECTED"
)


client.force_authenticate(
    user=customer
)


fake_response = client.post(
    customer_base,
    {
        "file": make_fake_png(),
    },
    format="multipart",
)


assert_status(
    fake_response,
    400,
    (
        "Fake PNG content rejected"
    ),
)


print(
    "PASS: file extension alone "
    "is not trusted"
)


heading(
    "12. CLOSED REQUEST UPLOAD BLOCKED"
)


quote_request.status = (
    QuoteRequest.Status.QUOTED
)

quote_request.save(
    update_fields=[
        "status",
        "updated_at",
    ]
)


closed_response = client.post(
    customer_base,
    {
        "file": make_png(
            "late-attachment.png"
        ),
    },
    format="multipart",
)


assert_status(
    closed_response,
    400,
    (
        "Attachment upload blocked "
        "after quote request closes"
    ),
)


quote_request.status = (
    QuoteRequest.Status.OPEN
)

quote_request.save(
    update_fields=[
        "status",
        "updated_at",
    ]
)


heading(
    "13. CLEAN UP"
)


attachment.refresh_from_db()


if attachment.file:
    attachment.file.storage.delete(
        attachment.file.name
    )

attachment.delete()
quote_request.delete()

service.delete()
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

assert not private_storage.exists(
    object_key
)


print(
    "Temporary records and "
    "S3 object removed."
)


heading(
    "STAGE 33C.3B PASSED"
)


print(
    "Customer private upload      PASS"
)

print(
    "Opaque storage key           PASS"
)

print(
    "Private bucket isolation     PASS"
)

print(
    "No private URL leakage       PASS"
)

print(
    "Customer signed download     PASS"
)

print(
    "Order manager access         PASS"
)

print(
    "Catalog manager denied       PASS"
)

print(
    "Unrelated customer denied    PASS"
)

print(
    "Cross-vendor access denied   PASS"
)

print(
    "Content validation           PASS"
)

print(
    "Closed-request upload denied PASS"
)
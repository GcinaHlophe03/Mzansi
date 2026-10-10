import io
import uuid
from datetime import timedelta
from decimal import Decimal
from urllib.request import urlopen

from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import models
from django.utils import timezone

from PIL import Image
from rest_framework.test import APIClient

from apps.moderation.models import (
    Dispute,
    DisputeEvidence,
    Report,
    ReportEvidence,
)
from apps.moderation.services.evidence_service import (
    dispute_evidence_download_url,
    upload_dispute_evidence,
)
from apps.orders.models import (
    Order,
    SellerOrder,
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
        print(f"FAILED: {label}")
        print("Expected:", expected)
        print("Actual:", response.status_code)

        try:
            print(response.json())
        except Exception:
            print(response.content)

        raise AssertionError(label)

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
        name="fake-proof.png",
        content=(
            b"<html>"
            b"not really a png"
            b"</html>"
        ),
        content_type="image/png",
    )


def primitive_value(
    field,
    *,
    test_id,
):
    if field.choices:
        return field.choices[0][0]

    if isinstance(
        field,
        models.BooleanField,
    ):
        return False

    if isinstance(
        field,
        models.UUIDField,
    ):
        return uuid.uuid4()

    if isinstance(
        field,
        models.EmailField,
    ):
        return (
            f"stage33-{test_id}"
            "@example.com"
        )

    if isinstance(
        field,
        models.SlugField,
    ):
        return (
            f"stage33-{test_id}"
        )

    if isinstance(
        field,
        models.CharField,
    ):
        if field.name == "currency":
            return "ZAR"

        if "number" in field.name:
            return (
                f"ST33-{test_id}"
            )

        if "code" in field.name:
            return (
                f"ST33-{test_id}"
            )

        return (
            f"stage33-{field.name}-"
            f"{test_id}"
        )[: field.max_length]

    if isinstance(
        field,
        models.TextField,
    ):
        return "Stage 33 test data."

    if isinstance(
        field,
        models.DecimalField,
    ):
        return Decimal("100.00")

    if isinstance(
        field,
        models.IntegerField,
    ):
        return 1

    if isinstance(
        field,
        models.FloatField,
    ):
        return 1.0

    if isinstance(
        field,
        models.JSONField,
    ):
        return {}

    if isinstance(
        field,
        models.DateTimeField,
    ):
        return timezone.now()

    if isinstance(
        field,
        models.DateField,
    ):
        return timezone.localdate()

    if isinstance(
        field,
        models.DurationField,
    ):
        return timedelta(hours=1)

    raise RuntimeError(
        (
            "Test fixture cannot populate "
            f"{field.name} "
            f"({field.__class__.__name__})."
        )
    )


def create_fixture(
    model_class,
    *,
    relations=None,
    test_id,
    **supplied,
):
    relations = relations or {}
    values = dict(supplied)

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
            if field.name in relations:
                values[field.name] = (
                    relations[field.name]
                )
                continue

            raise RuntimeError(
                (
                    f"{model_class.__name__} "
                    "has an unexpected required "
                    f"relation '{field.name}'."
                )
            )

        values[field.name] = (
            primitive_value(
                field,
                test_id=test_id,
            )
        )

    return model_class.objects.create(
        **values
    )


test_id = uuid.uuid4().hex[:12]

private_storage = storages["private"]
public_storage = storages["public"]


heading(
    "STAGE 33C.5B - MODERATION EVIDENCE SECURITY TEST"
)


heading(
    "1. CREATE USERS"
)


customer = User.objects.create_user(
    email=(
        f"stage33-dispute-customer-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


other_customer = User.objects.create_user(
    email=(
        f"stage33-dispute-other-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


vendor_owner = User.objects.create_user(
    email=(
        f"stage33-dispute-vendor-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


order_manager = User.objects.create_user(
    email=(
        f"stage33-dispute-manager-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


catalog_manager = User.objects.create_user(
    email=(
        f"stage33-dispute-catalog-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


other_vendor_user = User.objects.create_user(
    email=(
        f"stage33-other-vendor-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


ops_user = User.objects.create_user(
    email=(
        f"stage33-ops-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


ops_user.is_staff = True
ops_user.save(
    update_fields=["is_staff"]
)


reported_user = User.objects.create_user(
    email=(
        f"stage33-reported-"
        f"{test_id}@example.com"
    ),
    password="Stage33-Test-123!",
)


heading(
    "2. CREATE VENDOR FIXTURE"
)


vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Vendor {test_id}"
    ),
    trading_name=(
        f"Stage33 Vendor {test_id}"
    ),
    created_by=vendor_owner,
)


other_vendor = Vendor.objects.create(
    legal_name=(
        f"Stage 33 Other Vendor "
        f"{test_id}"
    ),
    trading_name=(
        f"Other Vendor {test_id}"
    ),
    created_by=other_vendor_user,
)


VendorMembership.objects.create(
    vendor=vendor,
    user=vendor_owner,
    role=VendorMembership.Role.OWNER,
    status=VendorMembership.Status.ACTIVE,
)


VendorMembership.objects.create(
    vendor=vendor,
    user=order_manager,
    role=(
        VendorMembership
        .Role
        .ORDER_MANAGER
    ),
    status=VendorMembership.Status.ACTIVE,
)


VendorMembership.objects.create(
    vendor=vendor,
    user=catalog_manager,
    role=(
        VendorMembership
        .Role
        .CATALOG_MANAGER
    ),
    status=VendorMembership.Status.ACTIVE,
)


VendorMembership.objects.create(
    vendor=other_vendor,
    user=other_vendor_user,
    role=VendorMembership.Role.OWNER,
    status=VendorMembership.Status.ACTIVE,
)


store = Store.objects.create(
    vendor=vendor,
    name=(
        f"Stage 33 Store {test_id}"
    ),
    slug=(
        f"stage33-store-{test_id}"
    ),
    status=Store.Status.ACTIVE,
    created_by=vendor_owner,
)


heading(
    "3. CREATE ORDER + DISPUTE FIXTURE"
)


order = create_fixture(
    Order,
    relations={
        "customer": customer,
    },
    test_id=test_id,
)


seller_order = create_fixture(
    SellerOrder,
    relations={
        "order": order,
        "vendor": vendor,
        "store": store,
    },
    test_id=test_id,
)


dispute = Dispute.objects.create(
    order=order,
    seller_order=seller_order,
    customer=customer,
    vendor=vendor,
    dispute_type=(
        Dispute
        .DisputeType
        .ITEM_NOT_AS_DESCRIBED
    ),
    description=(
        "Stage 33 evidence test."
    ),
    disputed_amount=(
        Decimal("100.00")
    ),
)


print(
    "Order:",
    order.pk,
)

print(
    "Seller order:",
    seller_order.pk,
)

print(
    "Dispute:",
    dispute.pk,
)


client = APIClient(
    HTTP_HOST="127.0.0.1"
)


customer_dispute_url = (
    f"/api/v1/disputes/"
    f"{dispute.id}/"
    "evidence/"
)


seller_dispute_url = (
    f"/api/v1/seller/disputes/"
    f"{dispute.id}/"
    "evidence/"
)


heading(
    "4. CUSTOMER DISPUTE EVIDENCE"
)


client.force_authenticate(
    user=customer
)


upload_response = client.post(
    customer_dispute_url,
    {
        "description": (
            "Photo proving item condition."
        ),
        "file": make_png(
            "customer-private-proof.png"
        ),
    },
    format="multipart",
)


assert_status(
    upload_response,
    201,
    "Customer uploads dispute evidence",
)


upload_data = upload_response.json()


assert "file" not in upload_data
assert "url" not in upload_data
assert "checksum_sha256" not in upload_data


evidence = (
    DisputeEvidence.objects
    .get(
        pk=upload_data["id"]
    )
)


evidence_key = evidence.file.name


assert evidence_key.startswith(
    (
        "dispute-evidence/"
        f"{dispute.id}/"
    )
)


assert (
    "customer-private-proof"
    not in evidence_key.lower()
)


assert private_storage.exists(
    evidence_key
)


assert not public_storage.exists(
    evidence_key
)


assert evidence.retention_until
assert evidence.legal_hold is False


remaining = (
    evidence.retention_until
    - timezone.now()
)


assert (
    timedelta(days=364)
    < remaining
    < timedelta(days=366)
)


print(
    "PASS: private opaque storage"
)

print(
    "PASS: retention metadata set"
)

print(
    "PASS: no private URL leaked"
)


heading(
    "5. CUSTOMER SIGNED DOWNLOAD"
)


download = client.get(
    (
        f"{customer_dispute_url}"
        f"{evidence.id}/"
        "download/"
    )
)


assert_status(
    download,
    200,
    "Customer gets signed URL",
)


signed_url = (
    download.json()["url"]
)


assert (
    download.json()["expires_in"]
    == 300
)


assert (
    "x-amz-signature="
    in signed_url.lower()
)


assert (
    "x-amz-expires=300"
    in signed_url.lower()
)


with urlopen(
    signed_url,
    timeout=10,
) as result:
    assert result.status == 200
    assert len(result.read()) > 0


print(
    "PASS: signed private download"
)


heading(
    "6. VENDOR ORDER MANAGER ACCESS"
)


client.force_authenticate(
    user=order_manager
)


vendor_list = client.get(
    seller_dispute_url
)


assert_status(
    vendor_list,
    200,
    (
        "Order manager lists "
        "dispute evidence"
    ),
)


assert len(
    vendor_list.json()
) == 1


vendor_download = client.get(
    (
        f"{seller_dispute_url}"
        f"{evidence.id}/"
        "download/"
    )
)


assert_status(
    vendor_download,
    200,
    (
        "Order manager downloads "
        "shared evidence"
    ),
)


heading(
    "7. CATALOG MANAGER DENIED"
)


client.force_authenticate(
    user=catalog_manager
)


assert_status(
    client.get(
        seller_dispute_url
    ),
    403,
    "Catalog manager denied",
)


heading(
    "8. UNRELATED CUSTOMER DENIED"
)


client.force_authenticate(
    user=other_customer
)


assert_status(
    client.get(
        customer_dispute_url
    ),
    404,
    (
        "Unrelated customer "
        "cannot view dispute"
    ),
)


heading(
    "9. CROSS-VENDOR ACCESS DENIED"
)


client.force_authenticate(
    user=other_vendor_user
)


other_vendor_response = (
    client.get(
        seller_dispute_url
    )
)


assert (
    other_vendor_response.status_code
    in {403, 404}
)


print(
    "PASS: unrelated vendor denied"
)


heading(
    "10. OPS-ONLY EVIDENCE"
)


ops_evidence = (
    upload_dispute_evidence(
        dispute=dispute,
        user=ops_user,
        description=(
            "Internal fraud analysis."
        ),
        file=make_png(
            "internal-fraud-proof.png"
        ),
        visibility=(
            DisputeEvidence
            .Visibility
            .OPS_ONLY
        ),
    )
)


assert (
    ops_evidence.visibility
    ==
    DisputeEvidence
    .Visibility
    .OPS_ONLY
)


client.force_authenticate(
    user=customer
)


customer_visible = (
    client.get(
        customer_dispute_url
    )
)


assert_status(
    customer_visible,
    200,
    (
        "Customer list remains "
        "accessible"
    ),
)


visible_ids = {
    row["id"]
    for row
    in customer_visible.json()
}


assert str(
    evidence.id
) in visible_ids


assert str(
    ops_evidence.id
) not in visible_ids


client.force_authenticate(
    user=order_manager
)


vendor_visible = client.get(
    seller_dispute_url
)


assert_status(
    vendor_visible,
    200,
    (
        "Vendor list remains "
        "accessible"
    ),
)


vendor_ids = {
    row["id"]
    for row
    in vendor_visible.json()
}


assert str(
    ops_evidence.id
) not in vendor_ids


for actor in (
    customer,
    order_manager,
):
    try:
        dispute_evidence_download_url(
            evidence=ops_evidence,
            user=actor,
        )
    except PermissionError:
        pass
    else:
        raise AssertionError(
            (
                "OPS_ONLY evidence leaked "
                "to a dispute party."
            )
        )


print(
    "PASS: operations-only "
    "evidence hidden from parties"
)


heading(
    "11. FAKE FILE REJECTED"
)


client.force_authenticate(
    user=customer
)


fake_response = client.post(
    customer_dispute_url,
    {
        "description": "Fake upload.",
        "file": make_fake_png(),
    },
    format="multipart",
)


assert_status(
    fake_response,
    400,
    "Fake image rejected",
)


heading(
    "12. CLOSED DISPUTE BLOCKS NEW EVIDENCE"
)


dispute.status = (
    Dispute.Status.CLOSED
)


dispute.save(
    update_fields=[
        "status",
        "updated_at",
    ]
)


closed_upload = client.post(
    customer_dispute_url,
    {
        "description": (
            "Should not be accepted."
        ),
        "file": make_png(
            "late-evidence.png"
        ),
    },
    format="multipart",
)


assert_status(
    closed_upload,
    400,
    (
        "Closed dispute rejects "
        "new evidence"
    ),
)


heading(
    "13. REPORT EVIDENCE PRIVACY"
)


report = Report.objects.create(
    reporter=customer,
    target_type=(
        Report.TargetType.USER
    ),
    target_id=reported_user.id,
    target_snapshot={
        "user_id": str(
            reported_user.id
        ),
    },
    reason=(
        Report.Reason.HARASSMENT
    ),
    description=(
        "Private moderation report."
    ),
)


report_url = (
    "/api/v1/moderation/"
    f"reports/{report.id}/"
    "evidence/"
)


client.force_authenticate(
    user=customer
)


report_upload = client.post(
    report_url,
    {
        "description": (
            "Private screenshot evidence."
        ),
        "file": make_png(
            "private-report-proof.png"
        ),
    },
    format="multipart",
)


assert_status(
    report_upload,
    201,
    (
        "Reporter uploads "
        "moderation evidence"
    ),
)


report_evidence = (
    ReportEvidence.objects.get(
        pk=(
            report_upload
            .json()["id"]
        )
    )
)


report_key = (
    report_evidence.file.name
)


assert report_key.startswith(
    (
        "moderation-report-evidence/"
        f"{report.id}/"
    )
)


assert private_storage.exists(
    report_key
)


assert not public_storage.exists(
    report_key
)


assert (
    report_evidence.retention_until
    is not None
)


report_download = client.get(
    (
        f"{report_url}"
        f"{report_evidence.id}/"
        "download/"
    )
)


assert_status(
    report_download,
    200,
    "Reporter downloads own evidence",
)


client.force_authenticate(
    user=reported_user
)


reported_party_list = client.get(
    report_url
)


assert_status(
    reported_party_list,
    404,
    (
        "Reported user cannot "
        "see reporter evidence"
    ),
)


reported_party_download = (
    client.get(
        (
            f"{report_url}"
            f"{report_evidence.id}/"
            "download/"
        )
    )
)


assert_status(
    reported_party_download,
    404,
    (
        "Reported user cannot "
        "download reporter evidence"
    ),
)


print(
    "PASS: moderation report "
    "evidence protects reporter"
)


heading(
    "14. CLEAN UP"
)


private_keys = [
    evidence_key,
    ops_evidence.file.name,
    report_key,
]


for item in list(
    DisputeEvidence.objects
    .filter(dispute=dispute)
):
    if item.file:
        try:
            item.file.storage.delete(
                item.file.name
            )
        except Exception:
            pass


for item in list(
    ReportEvidence.objects
    .filter(report=report)
):
    if item.file:
        try:
            item.file.storage.delete(
                item.file.name
            )
        except Exception:
            pass


DisputeEvidence.objects.filter(
    dispute=dispute
).delete()


ReportEvidence.objects.filter(
    report=report
).delete()


report.delete()
dispute.delete()

seller_order.delete()
order.delete()

VendorMembership.objects.filter(
    user__in=[
        vendor_owner,
        order_manager,
        catalog_manager,
        other_vendor_user,
    ]
).delete()

store.delete()
vendor.delete()
other_vendor.delete()


for user in [
    customer,
    other_customer,
    vendor_owner,
    order_manager,
    catalog_manager,
    other_vendor_user,
    ops_user,
    reported_user,
]:
    user.delete()


for key in private_keys:
    assert not private_storage.exists(
        key
    )


print(
    "Temporary database records "
    "and S3 objects removed."
)


heading(
    "STAGE 33C.5B PASSED"
)


print(
    "Customer dispute evidence      PASS"
)

print(
    "Vendor dispute access          PASS"
)

print(
    "Cross-vendor isolation         PASS"
)

print(
    "Catalog role denied            PASS"
)

print(
    "Opaque private keys            PASS"
)

print(
    "Signed URL expiry              PASS"
)

print(
    "OPS-only evidence isolation    PASS"
)

print(
    "Retention metadata             PASS"
)

print(
    "Fake content rejected          PASS"
)

print(
    "Closed dispute upload denied   PASS"
)

print(
    "Reporter evidence privacy      PASS"
)
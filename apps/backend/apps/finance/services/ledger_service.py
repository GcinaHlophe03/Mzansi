from decimal import Decimal

from django.db import transaction

from apps.finance.models import (
    VendorBalance,
    VendorLedgerEntry,
)


@transaction.atomic
def post_entry(
    *,
    vendor,
    entry_type,
    balance_type,
    debit=Decimal("0.00"),
    credit=Decimal("0.00"),
    reference_type,
    reference_id,
    description="",
):
    existing = (
        VendorLedgerEntry.objects
        .filter(
            vendor=vendor,
            entry_type=entry_type,
            balance_type=balance_type,
            reference_type=reference_type,
            reference_id=reference_id,
        )
        .first()
    )

    if existing:
        return existing

    balance, _ = (
        VendorBalance.objects
        .select_for_update()
        .get_or_create(
            vendor=vendor
        )
    )

    if balance_type == (
        VendorLedgerEntry
        .BalanceType
        .PENDING
    ):
        current = (
            balance.pending_balance
        )

        new_balance = (
            current
            + credit
            - debit
        )

        balance.pending_balance = (
            new_balance
        )

    else:
        current = (
            balance.available_balance
        )

        new_balance = (
            current
            + credit
            - debit
        )

        balance.available_balance = (
            new_balance
        )

    if new_balance < 0:
        raise ValueError(
            "Vendor balance cannot become negative."
        )

    balance.save()

    return (
        VendorLedgerEntry.objects.create(
            vendor=vendor,
            entry_type=entry_type,
            balance_type=balance_type,
            debit=debit,
            credit=credit,
            balance_after=new_balance,
            reference_type=reference_type,
            reference_id=reference_id,
            description=description,
        )
    )


@transaction.atomic
def record_order_payment(
    *,
    order,
):
    for seller_order in (
        order.seller_orders
        .select_related("vendor")
        .all()
    ):
        reference = str(
            seller_order.id
        )

        post_entry(
            vendor=seller_order.vendor,
            entry_type=(
                VendorLedgerEntry
                .EntryType
                .SALE
            ),
            balance_type=(
                VendorLedgerEntry
                .BalanceType
                .PENDING
            ),
            credit=(
                seller_order.total_amount
            ),
            reference_type=(
                "SELLER_ORDER"
            ),
            reference_id=reference,
            description=(
                f"Sale from "
                f"{order.order_number}"
            ),
        )

        if (
            seller_order
            .commission_amount
            > 0
        ):
            post_entry(
                vendor=(
                    seller_order.vendor
                ),
                entry_type=(
                    VendorLedgerEntry
                    .EntryType
                    .COMMISSION
                ),
                balance_type=(
                    VendorLedgerEntry
                    .BalanceType
                    .PENDING
                ),
                debit=(
                    seller_order
                    .commission_amount
                ),
                reference_type=(
                    "SELLER_ORDER"
                ),
                reference_id=reference,
                description=(
                    "Mzansi marketplace "
                    "commission"
                ),
            )


@transaction.atomic
def release_seller_order_funds(
    *,
    seller_order,
):
    amount = (
        seller_order
        .vendor_net_amount
    )

    reference = str(
        seller_order.id
    )

    post_entry(
        vendor=seller_order.vendor,
        entry_type=(
            VendorLedgerEntry
            .EntryType
            .RELEASE
        ),
        balance_type=(
            VendorLedgerEntry
            .BalanceType
            .PENDING
        ),
        debit=amount,
        reference_type=(
            "SELLER_ORDER_RELEASE"
        ),
        reference_id=reference,
    )

    post_entry(
        vendor=seller_order.vendor,
        entry_type=(
            VendorLedgerEntry
            .EntryType
            .RELEASE
        ),
        balance_type=(
            VendorLedgerEntry
            .BalanceType
            .AVAILABLE
        ),
        credit=amount,
        reference_type=(
            "SELLER_ORDER_RELEASE"
        ),
        reference_id=reference,
    )
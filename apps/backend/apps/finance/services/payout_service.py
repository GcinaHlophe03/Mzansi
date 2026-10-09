from django.db import transaction

from apps.finance.models import (
    Payout,
    VendorBalance,
    VendorLedgerEntry,
)
from apps.finance.services.ledger_service import (
    post_entry,
)


@transaction.atomic
def request_payout(
    *,
    vendor,
    amount,
):
    balance, _ = (
        VendorBalance.objects
        .select_for_update()
        .get_or_create(
            vendor=vendor
        )
    )

    if amount <= 0:
        raise ValueError(
            "Payout must be positive."
        )

    if (
        balance.available_balance
        < amount
    ):
        raise ValueError(
            "Insufficient available balance."
        )

    payout = Payout.objects.create(
        vendor=vendor,
        amount=amount,
    )

    post_entry(
        vendor=vendor,
        entry_type=(
            VendorLedgerEntry
            .EntryType
            .PAYOUT
        ),
        balance_type=(
            VendorLedgerEntry
            .BalanceType
            .AVAILABLE
        ),
        debit=amount,
        reference_type="PAYOUT",
        reference_id=str(
            payout.id
        ),
        description="Vendor payout",
    )

    return payout
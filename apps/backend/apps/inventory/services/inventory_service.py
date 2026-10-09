from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.inventory.exceptions import (
    InsufficientStock,
    InvalidStockAdjustment,
    ReservationAlreadyProcessed,
    ReservationExpired,
)
from apps.inventory.models import (
    InventoryLevel,
    StockMovement,
    StockReservation,
)


def get_or_create_inventory_level(
    *,
    variant,
    location,
):
    level, _ = (
        InventoryLevel.objects.get_or_create(
            variant=variant,
            location=location,
        )
    )

    return level


@transaction.atomic
def adjust_stock(
    *,
    inventory_level,
    quantity_delta,
    movement_type,
    actor=None,
    reference_type="",
    reference_id="",
    note="",
):
    level = (
        InventoryLevel.objects
        .select_for_update()
        .get(pk=inventory_level.pk)
    )

    new_quantity = (
        level.quantity_on_hand
        + quantity_delta
    )

    if new_quantity < 0:
        raise InvalidStockAdjustment(
            "Stock cannot become negative."
        )

    if new_quantity < level.quantity_reserved:
        raise InvalidStockAdjustment(
            "Stock cannot be reduced below the "
            "currently reserved quantity."
        )

    level.quantity_on_hand = new_quantity
    level.save(
        update_fields=[
            "quantity_on_hand",
            "updated_at",
        ]
    )

    StockMovement.objects.create(
        inventory_level=level,
        movement_type=movement_type,
        quantity_delta=quantity_delta,
        balance_after=new_quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        note=note,
        created_by=actor,
    )

    return level


@transaction.atomic
def reserve_stock(
    *,
    inventory_level,
    quantity,
    actor=None,
    reference_type="",
    reference_id="",
    expires_in_minutes=15,
):
    if quantity <= 0:
        raise ValueError(
            "Reservation quantity must be positive."
        )

    level = (
        InventoryLevel.objects
        .select_for_update()
        .get(pk=inventory_level.pk)
    )

    if level.available_quantity < quantity:
        raise InsufficientStock(
            f"Requested {quantity}, but only "
            f"{level.available_quantity} available."
        )

    level.quantity_reserved += quantity

    level.save(
        update_fields=[
            "quantity_reserved",
            "updated_at",
        ]
    )

    return StockReservation.objects.create(
        inventory_level=level,
        quantity=quantity,
        created_by=actor,
        reference_type=reference_type,
        reference_id=reference_id,
        expires_at=(
            timezone.now()
            + timedelta(
                minutes=expires_in_minutes
            )
        ),
    )


@transaction.atomic
def release_reservation(
    *,
    reservation,
    expired=False,
):
    reservation = (
        StockReservation.objects
        .select_for_update()
        .select_related(
            "inventory_level"
        )
        .get(pk=reservation.pk)
    )

    if reservation.status != (
        StockReservation.Status.ACTIVE
    ):
        raise ReservationAlreadyProcessed(
            "Reservation is no longer active."
        )

    level = (
        InventoryLevel.objects
        .select_for_update()
        .get(
            pk=reservation.inventory_level_id
        )
    )

    level.quantity_reserved -= (
        reservation.quantity
    )

    level.save(
        update_fields=[
            "quantity_reserved",
            "updated_at",
        ]
    )

    reservation.status = (
        StockReservation.Status.EXPIRED
        if expired
        else StockReservation.Status.RELEASED
    )

    reservation.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return reservation


@transaction.atomic
def consume_reservation(
    *,
    reservation,
    actor=None,
    reference_type="ORDER",
    reference_id="",
):
    reservation = (
        StockReservation.objects
        .select_for_update()
        .get(pk=reservation.pk)
    )

    if reservation.status != (
        StockReservation.Status.ACTIVE
    ):
        raise ReservationAlreadyProcessed(
            "Reservation is no longer active."
        )

    if reservation.expires_at <= timezone.now():
        raise ReservationExpired(
            "Reservation has expired."
        )

    level = (
        InventoryLevel.objects
        .select_for_update()
        .get(
            pk=reservation.inventory_level_id
        )
    )

    level.quantity_reserved -= (
        reservation.quantity
    )

    level.quantity_on_hand -= (
        reservation.quantity
    )

    level.save(
        update_fields=[
            "quantity_reserved",
            "quantity_on_hand",
            "updated_at",
        ]
    )

    StockMovement.objects.create(
        inventory_level=level,
        movement_type=(
            StockMovement.MovementType.SALE
        ),
        quantity_delta=-reservation.quantity,
        balance_after=level.quantity_on_hand,
        created_by=actor,
        reference_type=reference_type,
        reference_id=reference_id,
    )

    reservation.status = (
        StockReservation.Status.CONSUMED
    )

    reservation.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return reservation
from django.db.models import F

from apps.inventory.models import InventoryLevel


def find_inventory_level(
    *,
    variant,
    quantity,
):
    return (
        InventoryLevel.objects
        .annotate(
            available=(
                F("quantity_on_hand")
                - F("quantity_reserved")
            )
        )
        .filter(
            variant=variant,
            location__is_active=True,
            available__gte=quantity,
        )
        .select_related("location")
        .order_by("-available")
        .first()
    )
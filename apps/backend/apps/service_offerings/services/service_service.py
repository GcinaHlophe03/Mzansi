from django.db import transaction

from apps.offerings.models import Offering
from apps.service_offerings.exceptions import (
    InvalidServiceOffering,
    InvalidServicePackage,
    ServiceCapacityReached,
)
from apps.service_offerings.models import (
    Service,
    ServicePackage,
)


@transaction.atomic
def create_service(
    *,
    offering,
    delivery_mode=(
        Service.DeliveryMode.PROVIDER_LOCATION
    ),
    estimated_duration_minutes=None,
    estimated_completion_days=None,
    max_active_jobs=None,
    accepting_new_work=True,
    accepts_quote_requests=False,
    requires_customer_address=False,
    service_radius_km=None,
    instructions="",
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(pk=offering.pk)
    )

    if offering.offering_type not in {
        Offering.OfferingType.SERVICE,
        Offering.OfferingType.BOOKABLE_SERVICE,
    }:
        raise InvalidServiceOffering(
            "Offering is not a service."
        )

    service = Service(
        offering=offering,
        delivery_mode=delivery_mode,
        estimated_duration_minutes=(
            estimated_duration_minutes
        ),
        estimated_completion_days=(
            estimated_completion_days
        ),
        max_active_jobs=max_active_jobs,
        accepting_new_work=(
            accepting_new_work
        ),
        accepts_quote_requests=(
            accepts_quote_requests
        ),
        requires_customer_address=(
            requires_customer_address
        ),
        service_radius_km=(
            service_radius_km
        ),
        instructions=instructions,
    )

    service.full_clean()
    service.save()

    return service


def require_service_capacity(
    *,
    service,
    current_active_jobs,
):
    if not service.accepting_new_work:
        raise ServiceCapacityReached(
            "Service is not accepting new work."
        )

    if service.max_active_jobs is None:
        return

    if current_active_jobs >= (
        service.max_active_jobs
    ):
        raise ServiceCapacityReached(
            "Service capacity has been reached."
        )


def create_service_package(
    *,
    service,
    name,
    price,
    description="",
    estimated_completion_days=None,
):
    if service.offering.pricing_type != (
        Offering.PricingType.PACKAGE
    ):
        raise InvalidServicePackage(
            "Packages require PACKAGE pricing."
        )

    return ServicePackage.objects.create(
        service=service,
        name=name,
        price=price,
        description=description,
        estimated_completion_days=(
            estimated_completion_days
        ),
    )
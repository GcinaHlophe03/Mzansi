from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.offerings.models import Offering
from apps.quotes.models import (
    Quote,
    QuoteRequest,
)


@transaction.atomic
def create_quote_request(
    *,
    service,
    customer,
    description,
    preferred_start_at=None,
    preferred_end_at=None,
    service_address_snapshot=None,
    customer_budget=None,
):
    if not (
        service.accepts_quote_requests
        or service.offering.pricing_type
        == Offering.PricingType.QUOTE_REQUIRED
    ):
        raise ValueError(
            "This service does not accept quotes."
        )

    return QuoteRequest.objects.create(
        service=service,
        customer=customer,
        description=description,
        preferred_start_at=(
            preferred_start_at
        ),
        preferred_end_at=(
            preferred_end_at
        ),
        service_address_snapshot=(
            service_address_snapshot or {}
        ),
        customer_budget=customer_budget,
        currency=service.offering.currency,
    )


@transaction.atomic
def create_quote(
    *,
    quote_request,
    created_by,
    valid_until,
    labour_amount=0,
    materials_amount=0,
    other_fees=0,
    tax_amount=0,
    terms="",
):
    request = (
        QuoteRequest.objects
        .select_for_update()
        .get(pk=quote_request.pk)
    )

    latest_version = (
        request.quotes.aggregate(
            highest=Max("version")
        )["highest"]
        or 0
    )

    total = (
        labour_amount
        + materials_amount
        + other_fees
        + tax_amount
    )

    return Quote.objects.create(
        quote_request=request,
        version=latest_version + 1,
        labour_amount=labour_amount,
        materials_amount=materials_amount,
        other_fees=other_fees,
        tax_amount=tax_amount,
        total_amount=total,
        currency=request.currency,
        terms=terms,
        valid_until=valid_until,
        created_by=created_by,
    )


@transaction.atomic
def send_quote(
    *,
    quote,
):
    quote = (
        Quote.objects
        .select_for_update()
        .select_related("quote_request")
        .get(pk=quote.pk)
    )

    if quote.status != Quote.Status.DRAFT:
        raise ValueError(
            "Only draft quotes may be sent."
        )

    Quote.objects.filter(
        quote_request=quote.quote_request,
        status=Quote.Status.SENT,
    ).exclude(
        pk=quote.pk
    ).update(
        status=Quote.Status.SUPERSEDED
    )

    quote.status = Quote.Status.SENT
    quote.sent_at = timezone.now()
    quote.save(
        update_fields=[
            "status",
            "sent_at",
        ]
    )

    request = quote.quote_request
    request.status = (
        QuoteRequest.Status.QUOTED
    )
    request.save(
        update_fields=["status"]
    )

    return quote


@transaction.atomic
def accept_quote(
    *,
    quote,
):
    quote = (
        Quote.objects
        .select_for_update()
        .select_related("quote_request")
        .get(pk=quote.pk)
    )

    if quote.status != Quote.Status.SENT:
        raise ValueError(
            "Only sent quotes may be accepted."
        )

    if quote.valid_until <= timezone.now():
        quote.status = Quote.Status.EXPIRED
        quote.save(
            update_fields=["status"]
        )
        raise ValueError(
            "Quote has expired."
        )

    quote.status = Quote.Status.ACCEPTED
    quote.accepted_at = timezone.now()
    quote.save(
        update_fields=[
            "status",
            "accepted_at",
        ]
    )

    request = quote.quote_request
    request.status = (
        QuoteRequest.Status.ACCEPTED
    )
    request.save(
        update_fields=["status"]
    )

    Quote.objects.filter(
        quote_request=request,
        status=Quote.Status.SENT,
    ).exclude(
        pk=quote.pk
    ).update(
        status=Quote.Status.SUPERSEDED
    )

    return quote
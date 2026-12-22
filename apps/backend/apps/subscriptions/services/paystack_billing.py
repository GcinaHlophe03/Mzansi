import re

from django.conf import settings
from django.db import transaction

from apps.payments.providers.paystack import PaystackError, PaystackGateway
from apps.subscriptions.models import PayfastMandate
from apps.subscriptions.services.payfast_billing import record_charge


def enroll(mandate, email):
    # A unique plan binds subsequent provider-generated renewal references
    # to this mandate even if one owner pays for multiple businesses.
    gateway = PaystackGateway()
    amount = int(mandate.amount * 100)
    plan = gateway.request("plan", {
        "name": f"Mzansi {mandate.plan.name} {mandate.pk}",
        "interval": "monthly", "currency": "ZAR", "amount": amount,
    })
    if (not isinstance(plan, dict) or not plan.get("plan_code")
            or type(plan.get("id")) is not int):
        raise PaystackError()
    mandate.paystack_plan = plan["plan_code"]
    mandate.paystack_plan_id = plan["id"]
    mandate.save(update_fields=["paystack_plan", "paystack_plan_id"])
    result = gateway.initialize({
        "reference": f"monthly-{mandate.pk}", "plan": mandate.paystack_plan,
        "email": email, "currency": "ZAR", "amount": amount, "channels": ["card"],
        "callback_url": settings.WEB_URL.rstrip("/") + "/dashboard/business/?billing=return",
    })
    mandate.paystack_checkout_url = result["checkout_url"]
    mandate.save(update_fields=["paystack_checkout_url"])
    return {"url": result["checkout_url"], "method": "GET", "fields": {}}


def disable(code):
    if not re.fullmatch(r"SUB_[a-zA-Z0-9]+", code):
        return False
    gateway = PaystackGateway()
    subscription = gateway.request("subscription/" + code)
    if not isinstance(subscription, dict) or subscription.get("subscription_code") != code:
        return False
    if subscription.get("status") in ("non-renewing", "cancelled", "complete"):
        return True
    if not subscription.get("email_token"):
        return False
    gateway.request("subscription/disable", {"code": code, "token": subscription["email_token"]})
    return True


def settle_monthly(charge):
    plan = charge.get("plan") or charge.get("plan_object")
    if isinstance(plan, dict):
        plan = plan.get("plan_code")
    mandates = PayfastMandate.objects.filter(
        sandbox=settings.PAYFAST_SANDBOX, paystack_plan__isnull=False,
    )
    reference = charge["reference"]
    if reference.startswith("monthly-"):
        mandate = mandates.filter(pk=reference[8:]).first()
        if mandate and plan and plan != mandate.paystack_plan:
            raise ValueError()
    elif isinstance(plan, str) and plan:
        mandate = mandates.filter(paystack_plan=plan).first()
    else:
        return False
    if not mandate:
        return False
    if charge["amount"] != mandate.amount * 100:
        raise ValueError()
    customer = (charge.get("customer") or {}).get("id")
    if type(customer) is not int:
        raise ValueError()
    rows = PaystackGateway().request(
        f"subscription?plan={mandate.paystack_plan_id}&customer={customer}"
    )
    if not isinstance(rows, list) or len(rows) != 1:
        raise PaystackError()
    code = rows[0].get("subscription_code", "")
    if not re.fullmatch(r"SUB_[a-zA-Z0-9]+", code):
        raise PaystackError()
    with transaction.atomic():
        record_charge(mandate.pk, str(charge["id"]), code, mandate.amount)
    return True

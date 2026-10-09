class VendorPolicyCodes:
    """
    Stable identifiers for policies vendors must accept.

    The actual legal documents and wording will be
    managed later in the legal/policy domain.
    """

    VENDOR_AGREEMENT = "vendor_agreement"

    MARKETPLACE_RULES = "marketplace_rules"

    PROHIBITED_ITEMS = "prohibited_items"

    DATA_PROCESSING = "data_processing"

    PAYOUT_TERMS = "payout_terms"


REQUIRED_VENDOR_POLICIES = [
    VendorPolicyCodes.VENDOR_AGREEMENT,
    VendorPolicyCodes.MARKETPLACE_RULES,
    VendorPolicyCodes.PROHIBITED_ITEMS,
    VendorPolicyCodes.DATA_PROCESSING,
    VendorPolicyCodes.PAYOUT_TERMS,
]
class VendorOnboardingError(Exception):
    """Base onboarding-domain exception."""


class VendorOnboardingPermissionDenied(
    VendorOnboardingError
):
    pass


class OnboardingNotReady(
    VendorOnboardingError
):
    def __init__(
        self,
        *,
        missing_items,
    ):
        self.missing_items = missing_items

        super().__init__(
            "Vendor onboarding cannot be submitted "
            "because required information is missing."
        )


class InvalidOnboardingTransition(
    VendorOnboardingError
):
    pass


class VerificationDocumentError(
    VendorOnboardingError
):
    pass
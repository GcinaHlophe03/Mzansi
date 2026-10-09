class OfferingError(Exception):
    """Base Offering-domain exception."""


class OfferingPublicationBlocked(
    OfferingError
):
    pass


class InvalidOfferingCategory(
    OfferingError
):
    pass


class InvalidOfferingTransition(
    OfferingError
):
    pass
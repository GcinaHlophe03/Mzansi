class SubscriptionError(Exception):
    """Base subscription-domain exception."""


class SubscriptionConfigurationError(
    SubscriptionError
):
    """
    Raised when subscription configuration is
    incomplete or invalid.
    """


class DefaultPlanNotConfigured(
    SubscriptionConfigurationError
):
    pass


class PlanLimitNotConfigured(
    SubscriptionConfigurationError
):
    pass


class FeatureNotAvailable(
    SubscriptionError
):
    def __init__(
        self,
        feature_key,
    ):
        self.feature_key = feature_key

        super().__init__(
            f"Feature '{feature_key}' is not "
            f"available on the vendor's current plan."
        )


class PlanLimitExceeded(
    SubscriptionError
):
    def __init__(
        self,
        *,
        limit_key,
        limit,
        current_usage,
        requested_increment,
    ):
        self.limit_key = limit_key
        self.limit = limit
        self.current_usage = current_usage
        self.requested_increment = (
            requested_increment
        )

        super().__init__(
            f"Plan limit '{limit_key}' exceeded. "
            f"Usage: {current_usage}/{limit}. "
            f"Requested additional: "
            f"{requested_increment}."
        )
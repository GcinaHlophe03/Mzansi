class BookingError(Exception):
    pass


class InvalidBookableService(BookingError):
    pass


class ResourceUnavailable(BookingError):
    pass


class BookingConflict(BookingError):
    pass


class BookingHoldExpired(BookingError):
    pass
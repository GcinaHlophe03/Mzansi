class InventoryError(Exception):
    pass


class InsufficientStock(InventoryError):
    pass


class InvalidStockAdjustment(InventoryError):
    pass


class ReservationUnavailable(InventoryError):
    pass


class ReservationExpired(InventoryError):
    pass


class ReservationAlreadyProcessed(InventoryError):
    pass
class ProductError(Exception):
    """Base physical-product domain exception."""


class InvalidProductOffering(ProductError):
    pass


class ProductAlreadyExists(ProductError):
    pass


class ProductStructureLocked(ProductError):
    pass


class InvalidProductOption(ProductError):
    pass


class InvalidVariantCombination(ProductError):
    pass


class DuplicateVariantCombination(ProductError):
    pass
class ServiceError(Exception):
    pass


class InvalidServiceOffering(ServiceError):
    pass


class ServiceCapacityReached(ServiceError):
    pass


class InvalidServicePackage(ServiceError):
    pass
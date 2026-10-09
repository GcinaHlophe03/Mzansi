class StoreError(Exception):
    pass


class StorePublicationBlocked(
    StoreError
):
    pass
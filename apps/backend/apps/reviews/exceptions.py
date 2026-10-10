class ReviewError(Exception):
    pass


class ReviewNotAllowed(ReviewError):
    pass


class ReviewAlreadyExists(ReviewError):
    pass


class ReviewReplyNotAllowed(ReviewError):
    pass
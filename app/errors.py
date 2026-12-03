class AppError(Exception):
    """A problem the visitor can understand. `code` is translated by the website."""

    def __init__(self, status: int, code: str, message: str, **params):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.params = params


def not_found():
    # Also used for records the person may not see, so it doesn't reveal they exist.
    return AppError(404, "not_found", "Not found.")


def forbidden():
    return AppError(403, "forbidden", "You are not allowed to do this.")

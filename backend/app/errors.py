"""Errors raised by services. main.py turns them into HTTP responses."""


class AppError(Exception):
    status_code = 400
    detail = "Bad request"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.detail
        super().__init__(self.detail)


class NotLoggedIn(AppError):
    status_code = 401
    detail = "Not logged in"


class WrongCredentials(AppError):
    status_code = 401
    detail = "Wrong email or password"


class NotFound(AppError):
    """Also used when the caller is not in the room, so existence is not leaked."""

    status_code = 404
    detail = "Not found"


class Forbidden(AppError):
    status_code = 403
    detail = "You are not allowed to do that"


class Invalid(AppError):
    """The request is well formed but breaks a business rule."""

    status_code = 422
    detail = "Invalid request"


class InvalidPhoto(AppError):
    status_code = 422
    detail = "That is not a usable photo"


class Conflict(AppError):
    """The request is valid but does not fit the current state."""

    status_code = 409
    detail = "That is not possible in the current state"


class InviteUnusable(AppError):
    status_code = 409
    detail = "This invite cannot be used"


class EmailTaken(AppError):
    status_code = 409
    detail = "That email is already registered"

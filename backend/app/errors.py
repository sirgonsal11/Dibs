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


class EmailTaken(AppError):
    status_code = 409
    detail = "That email is already registered"

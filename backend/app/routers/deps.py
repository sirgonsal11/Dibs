"""Dependencies shared by routers."""

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.errors import NotLoggedIn
from app.models import User
from app.services import auth
from app.storage import LocalStorage, Storage

AUTH_COOKIE = "access_token"


def get_storage() -> Storage:
    return LocalStorage(get_settings().storage_dir)


def get_current_user(
    token: str | None = Cookie(default=None, alias=AUTH_COOKIE),
    session: Session = Depends(get_session),
) -> User:
    if token is None:
        raise NotLoggedIn()
    return auth.user_from_token(session, token)

"""Settings read from environment variables (or backend/.env)."""

import secrets
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Local development credentials only, matching docker-compose.yml.
_DEV_SERVER = "mysql+pymysql://dibs:dibs@127.0.0.1:3306"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = f"{_DEV_SERVER}/dibs?charset=utf8mb4"
    test_database_url: str = f"{_DEV_SERVER}/dibs_test?charset=utf8mb4"

    # Signs login tokens. Unset, a random one is made at each start, so no
    # secret lives in the repo but restarting logs everyone out.
    jwt_secret: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32), min_length=32
    )
    # Where photos are kept (relative paths start from the backend folder).
    storage_dir: str = "data/photos"

    # Runs the reminder, auto-approve and retention jobs inside the API process.
    scheduler_enabled: bool = True

    # Must be true wherever the site is served over HTTPS.
    cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

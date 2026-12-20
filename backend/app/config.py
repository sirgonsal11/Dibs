"""Settings read from environment variables (or backend/.env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Local development credentials only, matching docker-compose.yml.
_DEV_SERVER = "mysql+pymysql://dibs:dibs@127.0.0.1:3306"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = f"{_DEV_SERVER}/dibs?charset=utf8mb4"
    test_database_url: str = f"{_DEV_SERVER}/dibs_test?charset=utf8mb4"


@lru_cache
def get_settings() -> Settings:
    return Settings()

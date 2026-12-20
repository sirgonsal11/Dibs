from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect

from app.config import get_settings
from app.models import Base
from tests.conftest import alembic_config


def test_downgrade_and_upgrade_from_empty(engine: Engine) -> None:
    config = alembic_config(get_settings().test_database_url)

    try:
        command.downgrade(config, "base")
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    finally:
        command.upgrade(config, "head")

    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())


def test_migration_matches_models(engine: Engine) -> None:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []

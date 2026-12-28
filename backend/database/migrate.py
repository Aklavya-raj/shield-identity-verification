"""Run and inspect Alembic migrations."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def alembic_config(database_path: Path) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS).replace("%", "%%"))
    config.attributes["database_path"] = database_path
    return config


def migrate(database_path: Path, revision: str = "head") -> None:
    database_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Create the file ourselves so that only this user can read it.
    database_path.touch(mode=0o600, exist_ok=True)
    command.upgrade(alembic_config(database_path), revision)


def is_current(engine: Engine) -> bool:
    head = ScriptDirectory(str(MIGRATIONS)).get_current_head()
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision() == head

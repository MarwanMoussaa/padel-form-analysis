from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from alembic import command
from alembic.config import Config
from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().db_url)


def upgrade_database() -> None:
    """Bring the database to the newest version, creating it on the first run."""
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    with get_engine().begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def get_db() -> Iterator[Session]:
    with Session(get_engine()) as db:
        yield db


Db = Annotated[Session, Depends(get_db)]

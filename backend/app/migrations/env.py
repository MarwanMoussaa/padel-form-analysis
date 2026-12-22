from alembic import context
from sqlalchemy import Connection

from app.config import get_settings
from app.db import get_engine
from app.models import Base


def run(connection: Connection) -> None:
    # Batch mode rebuilds tables, because SQLite cannot alter most columns in place.
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


# The app passes its own connection at startup. The alembic command line does not.
if (connection := context.config.attributes.get("connection")) is not None:
    run(connection)
else:
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    with get_engine().begin() as connection:
        run(connection)

from alembic import context

from backend.config import DEFAULT_DATABASE
from backend.database.engine import make_engine
from backend.database.models import Base

engine = make_engine(context.config.attributes.get("database_path", DEFAULT_DATABASE))

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        # SQLite can roll back table changes, so a failed migration leaves no trace.
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()

engine.dispose()

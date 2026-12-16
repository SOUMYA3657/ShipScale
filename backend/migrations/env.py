from alembic import context

from app.config import Settings
from app.db import Database
from app.models import metadata

if context.is_offline_mode():
    context.configure(url=Settings().database, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with Database(Settings().database).engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()

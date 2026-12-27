from alembic import context
from backend.database.models import Base
from backend.database.core import engine

with engine.connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

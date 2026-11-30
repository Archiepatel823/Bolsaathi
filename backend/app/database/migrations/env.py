from alembic import context
from app.database.session import engine
from app.models.entities import Base
from app.core.config import settings
from sqlalchemy import text
from sqlalchemy.schema import CreateSchema

with engine.connect() as connection:
    schema = settings.database_schema if connection.dialect.name == 'postgresql' else None
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True, version_table_schema=schema)
    with context.begin_transaction():
        if schema:
            connection.execute(CreateSchema(schema, if_not_exists=True))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        context.run_migrations()

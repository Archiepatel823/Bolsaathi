from contextlib import contextmanager
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from app.core.config import settings


def make_engine(url, schema=None):
    connect_args = {'check_same_thread': False, 'timeout': 20} if url.startswith('sqlite') else {}
    if schema and url.startswith(('postgresql', 'postgres:')):
        # An exclusive search path prevents accidentally using legacy public tables.
        import re
        if not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}', schema):
            raise ValueError('Invalid PostgreSQL schema name')
        connect_args['options'] = f'-csearch_path={schema}'
    engine = create_engine(url, connect_args=connect_args, hide_parameters=True)
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def pragmas(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('PRAGMA journal_mode=WAL')
    return engine


engine = make_engine(settings.database_url, settings.database_schema)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


@contextmanager
def transaction(factory=SessionLocal):
    with factory() as db:
        try:
            if db.bind.dialect.name == 'sqlite':
                db.execute(text('BEGIN IMMEDIATE'))
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise

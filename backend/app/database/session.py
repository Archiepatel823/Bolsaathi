from contextlib import contextmanager
import os
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings
import re

def make_engine(url, schema=None):
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")

    connect_args = (
        {"check_same_thread": False, "timeout": 20}
        if url.startswith("sqlite")
        else {}
    )

    engine_options = {}

    if schema and url.startswith(("postgresql", "postgres:")):
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", schema):
            raise ValueError("Invalid PostgreSQL schema name")

    is_postgres = url.startswith(("postgresql", "postgres:"))
    is_vercel = os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV")

    if is_postgres and is_vercel:
        engine_options["poolclass"] = NullPool

    engine = create_engine(
        url,
        connect_args=connect_args,
        hide_parameters=True,
        **engine_options,
    )

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def set_sqlite_pragmas(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")

    return engine


engine = make_engine(
    settings.database_url,
    settings.database_schema,
)

SessionLocal = sessionmaker(
    engine,
    expire_on_commit=False,
)


@contextmanager
def transaction(factory=SessionLocal):
    with factory() as db:
        try:
            if db.bind.dialect.name == "sqlite":
                db.execute(text("BEGIN IMMEDIATE"))

            elif settings.database_schema:
                db.execute(
                    text(f'SET LOCAL search_path TO "{settings.database_schema}"')
                )

            yield db
            db.commit()

        except Exception:
            db.rollback()
            raise

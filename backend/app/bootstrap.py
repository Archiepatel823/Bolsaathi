"""Container startup: migrate/seed local storage, then run the real API."""
import os
from pathlib import Path
from alembic import command
from alembic.config import Config
from app.core.config import settings
from app.database.seed import seed


def initialize() -> None:
    # Docker's fixed SQLite URL isolates the submission from a developer's Supabase DB.
    if settings.database_url.startswith('sqlite:///'):
        Path(settings.database_url.removeprefix('sqlite:///')).parent.mkdir(parents=True, exist_ok=True)
    command.upgrade(Config('alembic.ini'), 'head')
    seed()


if __name__ == '__main__':
    initialize()
    os.execvp('python', ['python', '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000'])

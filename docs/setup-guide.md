# Configuration and maintenance

## Python environment compatibility

Use Python 3.11 or newer. Do not recreate a virtual environment with a different Python version over an existing directory: compiled dependencies can remain from the previous interpreter. For example, a `pydantic_core` file named `*.cp313-win_amd64.pyd` cannot be loaded by Python 3.10.

If Pydantic reports `cannot import name 'ArgsKwargs'`, check `python --version` and the environment's `pyvenv.cfg`. Create a fresh environment with a supported interpreter and reinstall the lock file. This workspace's repaired Python 3.13 environment is named `.venv313`; activate it with `.\.venv313\Scripts\Activate.ps1` from `backend`, or invoke `.\.venv313\Scripts\python.exe` directly. Leave `.env` and the database in place.

Follow the root README's two-terminal setup. Run backend commands from `backend` because `.env`, SQLite paths and Alembic configuration resolve from the current directory. Database initialization is explicit; app startup never silently rewrites a schema. Seeding is idempotent by SKU and does not reset existing stock.

| Variable | Default / behavior |
|---|---|
| GEMINI_API_KEY | Empty; backend-only secret, voice disabled until configured |
| GEMINI_MODEL | gemini-3.8-live; check account access and current Google documentation |
| DATABASE_URL | sqlite:///./bolsaathi.db |
| CORS_ORIGINS | JSON array containing http://localhost:5173 and http://127.0.0.1:5173; exact origin matching |
| LOG_DIR | logs |
| LOG_MAX_BYTES | 5242880 per rotating primary file |
| LOG_BACKUP_COUNT | 3 archived files per primary log |
| VOICE_TIMEOUT_SECONDS | 900, total browser interaction timeout |
| AGENT_INSTRUCTION_FILE | Optional UTF-8 file appended to core multilingual/business instructions |
| VITE_API_ORIGIN | Empty for same-origin Vite proxy; otherwise backend origin without trailing slash |

To add a schema revision, install the Alembic dependencies, update ORM models, and create/review a new migration. Do not edit `0001` after sharing a database. `alembic upgrade head` applies migrations; downgrade is destructive and should only be used on disposable demo data.

Use `npm run build` to produce `frontend/dist`. A production static host needs a reverse proxy for `/api` including WebSocket upgrade, or a configured `VITE_API_ORIGIN` and exact CORS allowlist. The Vite development proxy is not part of the static build. Remote microphone use requires HTTPS/WSS. Keep a single backend process for voice resumption memory; multiple workers need shared session coordination before public deployment.

Logging filters deliberately duplicate INFO+ in `app.log`; `info.log` contains only INFO, `debug.log` only DEBUG, and `warn.log` WARNING/ERROR/CRITICAL. Exceptions in commerce diagnostics retain stack traces with SQL parameters hidden. Provider exceptions are logged by class only because their messages can contain confidential input. Request IDs are generated server-side, never accepted from user input.

There are no secrets or live audio fixtures in version control. The full dependency snapshot records the environment verified during development; platform-specific wheels are resolved by pip. PostgreSQL requires a separately installed compatible `psycopg` driver and `postgresql+psycopg://...` URL. Test it before migrating data; no automated legacy-data migration is provided.

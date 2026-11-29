# BolSaathi

A local, voice-first grocery shopping prototype for Hindi, English and Hinglish. React streams microphone audio through FastAPI to **Gemini Live using the official Google GenAI Python SDK**. Gemini calls validated commerce tools; SQLite persists carts, stock, demo orders and returns. There is no Wispr dependency, separate STT/TTS pipeline, payment gateway or real delivery.

## Run locally (Windows PowerShell)

Prerequisites: Python 3.11+ (verified with 3.13), Node.js 22+ (verified with 24), a microphone, and a Gemini API key with Live model access for voice. Shopping works without an API key.

```powershell
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY for voice. Never put it in frontend/.env.
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.database.seed
.venv/Scripts/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173** or **http://127.0.0.1:5173**, allow microphone access, and choose **Start talking**. Both local origins are allowed by default. Leave `VITE_API_ORIGIN` empty for local development to use Vite's REST/WebSocket proxy. Restart both servers after editing environment settings. Vite fails if port 5173 is occupied instead of silently switching to an unapproved origin. On macOS/Linux use `.venv/bin/python` instead of `.venv/Scripts/python`.

Try “Amul ka aadha litre doodh add kar do”, “Mere cart mein kya hai?”, or “Show me the cheapest atta”. The eight requested seed products use the specified prices, including Amul Milk 500 ml at ₹29. Product size and number of packs are independent.

## Behavior and boundaries

- One continuous native-audio Gemini session per active browser interaction; 16 kHz PCM input, 24 kHz PCM playback, transcripts, interruption handling, bounded queues, session resumption and cleanup.
- Search, add, update and remove work through either the UI or voice tools. Ambiguous requests are governed by the agent instruction to clarify; real model adherence requires live evaluation.
- Order/cancellation/return tools **prepare** a five-minute confirmation. Review and press **Confirm / पुष्टि करें**. The backend never lets Gemini self-authorize a consequential action. Spoken confirmation alone is deliberately insufficient in this prototype.
- Checkout checks stock and prices again, writes historical snapshots and clears the cart atomically. Confirmation retries return the stored result; tool-call IDs and REST `Idempotency-Key` deduplicate retries.
- Orders start `confirmed`; use **Simulate delivery** to test delivered-order returns. Cancellation restores inventory. Return requests do not process a refund or automatically restock inventory.
- Guest shopping credentials are saved in browser local storage, hashed in the database, and required for both REST and voice. Clearing browser storage loses access to that guest basket. No accounts or cross-device sign-in are implemented.
- SQLite and local files persist across restarts. Conversation transcripts stay in browser memory. Gemini resumption handles stay in backend memory for up to two hours; restarting the backend loses voice context, but commerce records remain.

## Architecture

```text
frontend/src/components    Catalogue, cart, orders, confirmation and voice UI
frontend/src/hooks         WebSocket and microphone lifecycle
frontend/src/services      REST client and PCM playback
frontend/public            AudioWorklet PCM capture
backend/app/api            REST routes and WebSocket entry point
backend/app/schemas        Strict tool argument schemas
backend/app/services       Shared commerce transactions and authorization
backend/app/repositories   Catalogue persistence access
backend/app/models         Normalized SQLAlchemy 2.x models
backend/app/database       Engine, seed and Alembic revisions
backend/app/voice          Official SDK, session bridge, agent instructions/tools
backend/app/core           Settings, errors and four-file logging
backend/tests              Commerce, API and mocked Live event tests
backend/scripts            Opt-in real-audio evaluation harness
docs                      Architecture, schema, protocol and verification notes
```

Framework pins are in `backend/requirements.txt`; the verified dependency snapshot is `backend/requirements.lock.txt`. Frontend dependencies are locked by `frontend/package-lock.json`. The SDK version verified here is `google-genai==2.34.0`. The default model is configurable via `GEMINI_MODEL=gemini-3.8-live`, matching the official documentation inspected on 2026-11-29. Account/model availability still requires a real connection.

Official references: [SDK quickstart](https://aistudio.google.com/docs/live-api/get-started-sdk), [audio capabilities](https://aistudio.google.com/docs/live-api/capabilities), [session management](https://aistudio.google.com/docs/live-api/session-management), [Google GenAI Python SDK](https://github.com/googleapis/python-genai).

## Test and build

```powershell
cd backend
.venv/Scripts/python -m pytest -q
cd ../frontend
npm run build
```

With both servers running and Google Chrome installed, run `npx playwright test` from `frontend` for browser workflows, mobile layout, and the microphone/missing-key error path. The tests create disposable guest records in the selected demo database; use a separate `DATABASE_URL` if you want to keep your demonstration data pristine. The microphone test uses Chrome's fake capture device and does not test speech recognition.

Actual speech evaluation requires your own recorded WAV fixtures and a configured API key. See [voice verification](docs/voice-verification.md). Mock tests do **not** establish multilingual audio accuracy. This implementation has not been validated with live microphone audio or a credentialed Gemini session in the development environment.

Logs rotate into exactly four primary files: `backend/logs/app.log` (INFO and above), `info.log` (INFO only), `debug.log` (DEBUG only), `warn.log` (WARNING and above). Rotation archives are additional files. Missing voice configuration produces a warning; no synthetic warning is emitted just to populate a log. Raw audio, transcripts and bearer credentials are not logged.

## Troubleshooting

| Problem | Resolution |
|---|---|
| Missing database tables | Run Alembic from `backend`; do not reuse the old prototype's database. |
| Voice unavailable | Set backend `GEMINI_API_KEY`, restart backend, verify model access/quota in Google AI Studio. |
| Microphone denied | Allow microphone access in browser settings. Use localhost or HTTPS; remote plain HTTP cannot capture audio. |
| Connection rejected | Match `CORS_ORIGINS` to the exact browser origin. Use the Vite proxy for local setup. |
| Disconnect/timeout | Reconnect manually. A valid in-memory Gemini handle resumes context; otherwise begin a fresh conversation. Cart data remains saved. |
| Cart changed during confirmation | Request a fresh order review. No stale proposal is executed. |
| Return rejected | Only delivered demo orders can be returned, once per order. |
| Guest credential no longer valid after DB reset | Clear only the `bolsaathi-session` key in browser local storage and reload. |

This is a local prototype, not hardened public hosting. Before exposing it publicly, add edge rate limiting, account authentication, retention policies, TLS, and deployment monitoring. Guest session creation is not rate-limited. PostgreSQL support uses SQLAlchemy's backend-neutral models and conditional stock updates, but has not been integration-tested; install `psycopg` and run migrations/tests before switching.

More: [architecture](docs/architecture.md), [database schema](docs/database-schema.md), [API protocol](docs/api-documentation.md), [configuration/setup](docs/setup-guide.md).

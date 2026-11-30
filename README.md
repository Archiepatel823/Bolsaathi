# BolSaathi

A local, voice-first grocery shopping prototype with an Indian-language selector and persistent conversation language. React streams microphone audio through FastAPI to **Gemini Live using the official Google GenAI Python SDK**. Gemini calls validated commerce tools; SQLite persists carts, stock, demo orders and returns. There is no Wispr dependency, separate STT/TTS pipeline, payment gateway or real delivery.

## One-command Docker demo

Install and start Docker Desktop with Linux containers and Docker Compose, then run from the repository root:

```powershell
docker compose up --build
```

Open **http://localhost:3000**. No `.env` file or secret is required. The actual shopping screen, catalogue, cart, checkout, reviews, tracking and support work without a key. Voice shows a clear missing-key message. The backend automatically migrates and seeds a separate SQLite database in the `shopping-data` volume; it does not use your Supabase database or copy your local `.env` into an image. Nginx serves the built React app and proxies REST and WebSocket traffic to the backend after its health check passes.

Optional: copy root `.env.example` to root `.env` and add `GEMINI_API_KEY` to enable live voice. `APP_PORT` changes the exposed port (default 3000). Recreate services after changing these values. `docker compose down` stops the app while retaining demo data. Avoid deleting the volume unless you want to erase that Docker demo's orders and reviews.

## Deploy on Vercel

This app deploys as separate frontend and backend Vercel projects and can use your Supabase PostgreSQL database. Follow the [Vercel deployment guide](docs/vercel-deployment.md) for project setup, environment variables, database initialization and verification.

## Updating an existing local/Supabase setup

With your backend virtual environment active, run `python -m alembic upgrade head` in `backend`, then restart the backend and frontend. Revision `0003` adds a nullable delivery-confirmation timestamp without dropping your tables. Saved names and addresses are retained, but each new order asks whether to reuse or change them. Docker applies this migration automatically to its own database.

## Language and comparisons

Choose **Conversation language** before starting voice, or leave automatic detection on. Automatic detection follows the language of each substantial user utterance, including switches during a call. Gujarati, Marathi and other Indian language choices persist across reconnects; brand names and short borrowed words do not change the response language. The prompt applies the current response language to prices, checkout summaries and error explanations too.

Google's [Live language documentation](https://ai.google.dev/gemini-api/docs/live-guide) lists languages including Gujarati and Marathi. Regional options such as Nimadi are best effort; this project does not guarantee fluent speech recognition or generation for every dialect. The assistant is instructed to ask before using an alternative. Live audio quality still needs testing with the chosen model and actual speakers.

For multiple brands, voice receives prices, average stars out of five, review counts, and recommendations grouped by identical pack size. It recommends the highest average rating among in-stock options, breaks ties by review count then price, and asks the customer to choose. Seeded ratings are labelled demo reviews, not verified product quality.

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

Try “Amul ka aadha litre doodh add kar do”, “Mere cart mein kya hai?”, or “Show me the cheapest atta”. The expanded seed contains 24 products, 48 pack options and 72 labelled sample reviews, retaining Amul Milk 500 ml at ₹29. Product size and number of packs are independent.

## Behavior and boundaries

- One continuous native-audio Gemini session per active browser interaction; 16 kHz PCM input, 24 kHz PCM playback, transcripts, interruption handling, bounded queues, session resumption and cleanup.
- Search, add, update and remove work through either the UI or voice tools. Ambiguous requests are governed by the agent instruction to clarify; real model adherence requires live evaluation.
- Checkout collects billing name, delivery address and a coupon decision, then prepares a five-minute final quote. After its spoken summary finishes, say **confirm order** / **order confirm kardo**, or press **Confirm / पुष्टि करें**. The backend verifies observed user consent; Gemini cannot self-authorize. Cancellation and return proposals still require the button.
- Checkout checks stock and prices again, writes historical snapshots and clears the cart atomically. Confirmation retries return the stored result; tool-call IDs and REST `Idempotency-Key` deduplicate retries.
- Orders have five persistent delivery stages, advanced under **My orders → Developer demo controls**. The **Support** tab files complaints and provides demo resolution controls. Reviews are editable 1–5 star ratings. Cancellation before dispatch restores inventory; returns require delivery and never process real refunds.
- See the [expanded demo walkthrough](docs/demo-walkthrough.md) for fees/coupons, spoken scripts, the manual checkout flow, migration `0002`, and performance changes.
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

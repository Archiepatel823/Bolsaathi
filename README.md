# BolSaathi

BolSaathi is a voice first grocery shopping assistant for India. Users can speak or type in Hindi, English, or natural Hinglish/code switching. The application includes an accessible React storefront, a FastAPI backend, a SQLite development database, optional Wispr transcription, and optional Gemini tool calling.

> **Demo scope:** The catalogue, basket, order tracking, cancellation, and return requests are simulated. No retailer, delivery service, payment processor, or actual refund is connected. Pending order, cancellation, and return actions require a separate explicit confirmation.

## Features

- Large voice control and live recording state, with a text fallback.
- Browser audio is resampled and encoded as mono, 16 kHz PCM WAV before it is uploaded.
- Wispr Flow integration stays on the backend; Hindi and English are provided as transcription languages. Hinglish is handled as mixed conversational text, not a language code.
- Gemini uses the Google GenAI Interactions API with a constrained set of catalogue, basket, order, and support tools. Tool arguments are validated on the backend. When `GEMINI_API_KEY` is absent, a clearly labelled deterministic demo assistant handles common requests. See Google's [official function calling guide](https://ai.google.dev/gemini-api/docs/function-calling).
- Backend controlled catalogue prices, stock validation, session basket totals, and demo order creation.
- Order cancellation and simulated return requests use a pending confirmation in the same browser session.
- Responsive UI, mobile layout, and browser speech synthesis for assistant replies.

## Architecture

```text
Browser (React/Vite)
  ├─ Text ─────────────────────────────────────────┐
  ├─ Mic → PCM WAV → POST /api/transcribe         │
  │                         └─ Wispr Flow API     │
  └─ Chat + session ID → FastAPI                   │
                            ├─ Gemini tool loop   │
                            ├─ Demo assistant     │
                            └─ SQLite database   ←┘
```

## Repository layout

```text
backend/app/main.py       FastAPI routes, services, agent tools, and SQLite data access
backend/.env.example      Backend configuration template
frontend/src/App.jsx      Storefront, basket, order views, and voice assistant
frontend/src/api.js       Browser API client and anonymous session ID
frontend/src/style.css    Responsive accessible visual system
```

## Local setup

Prerequisites: Python 3.10+ and Node.js 20+.

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The SQLite database is created and seeded on first start at `backend/app/bolsaathi.db`. The backend provides interactive API docs at `http://localhost:8000/docs` and health at `http://localhost:8000/api/health`.

### Frontend

In another terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). Microphone access requires localhost or HTTPS. If it is denied or Wispr is not configured, type requests in the assistant box.

## Configuration

Set these values in `backend/.env`. Keep real secrets out of source control.

| Variable | Purpose |
| --- | --- |
| `WISPR_API_KEY` | Wispr API bearer credential; leave empty to disable live voice transcription |
| `WISPR_API_URL` | Wispr endpoint; defaults to `https://platform-api.wisprflow.ai/api/v1/dash/api` |
| `GEMINI_API_KEY` | Google Gemini API key; absent means the limited demo assistant is used |
| `GEMINI_MODEL` | Configurable model name; defaults to `gemini-3.8-flash` |
| `DATABASE_URL` | SQLite path by default, or a PostgreSQL connection URL for managed hosting |
| `FRONTEND_ORIGIN` | Comma separated exact frontend origins allowed by CORS |
| `MAX_AUDIO_MB` | Maximum uploaded recording size, defaults to 12 MB |

For a persistent Supabase database, put its PostgreSQL connection or pooler URL in `DATABASE_URL` (keep the database password on the backend only). The backend creates the required tables and seed catalogue on first startup. Local SQLite remains the no-credentials development fallback.

Set `VITE_API_BASE_URL` in `frontend/.env` if the API is not at `http://localhost:8000`.

Wispr and Gemini credentials are optional for local UI and fallback demos. Live transcription and Gemini require credentials and are subject to each provider's availability, quotas, and billing terms. The Gemini fallback covers only common demo commands and is not a substitute for the configured model.

## API overview

- `GET /api/health`
- `GET /api/products?q=&sort=` and `GET /api/products/{product_id}`
- `POST /api/transcribe` (multipart `file` WAV and `session_id`)
- `POST /api/assistant/chat` (`message`, `session_id`)
- `GET /api/cart?session_id=`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{product_id}`
- `GET /api/orders?session_id=`, `GET /api/orders/{order_id}`, `POST /api/orders`, `POST /api/orders/{order_id}/cancel`, `POST /api/orders/{order_id}/return`
- `GET /api/support/requests?session_id=`

Shopping state is scoped to a random browser session ID kept in `sessionStorage`. This is anonymous demo continuity, not user authentication. Clear browser session storage to start a new basket.

## Deployment notes

- Deploy the frontend as a Vercel static Vite app with `frontend` as the root and `VITE_API_BASE_URL` set to the HTTPS API URL.
- Deploy FastAPI on a Python host (Render, Fly.io, or equivalent), set `FRONTEND_ORIGIN` to the exact HTTPS frontend origin, and set provider secrets in the host's secret manager.
- Use PostgreSQL (including Supabase PostgreSQL) for hosted, multi-instance deployments. SQLite is intended for local development and single-instance demonstrations; an ephemeral host filesystem loses baskets/orders on restart.
- Use HTTPS in production. Keep Wispr and Gemini credentials only in backend environment variables. Do not expose the Gemini or Wispr key as a Vite variable.
- No real retailer, payment, delivery, or refund integrations are present. Configure provider spending limits and review current provider terms before enabling external calls.

## Checks

Backend tests:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m pytest
```

Frontend production build:

```powershell
cd frontend
npm install
npm run build
```

## Demo script

1. Start the backend and frontend; open the app on localhost.
2. In the assistant, type or speak **“Mujhe ek kilo atta chahiye”**. The catalogue includes 1 kg packs and results are added to the basket.
3. Ask **“Amul ka doodh add kar do”**, then **“Mere cart mein kya hai?”**.
4. Say **“Place order”**. Review the demo notice and explicitly select **Haan, confirm kijiye**.
5. Open Orders and show the simulated order ID and status. Try a cancellation request and confirm it in a separate turn.
6. Repeat a catalogue query in English (for example, **“What is the price of Tata Salt?”**) and Hinglish.

## Known limitations

- Only an initial grocery catalogue is seeded; it is for demonstrating the workflow, not a live inventory feed.
- Without provider credentials, speech upload and Gemini are unavailable; text shopping uses the limited demo command parser.
- The frontend browser speech voice depends on voices installed by the user's browser/OS.
- The app is a production oriented prototype, not ready to process real commerce: it uses anonymous browser sessions and has no retailer, payment, or delivery integration. Add user authentication, managed database backups, monitoring, and operational rate limits before accepting real users.

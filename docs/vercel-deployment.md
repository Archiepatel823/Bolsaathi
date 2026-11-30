# Deploy BolSaathi on Vercel

This repository deploys as two Vercel projects from the same Git repository: the React frontend and the FastAPI backend. The backend needs PostgreSQL because Vercel function filesystems are read-only apart from temporary `/tmp` storage. Live voice uses FastAPI's WebSocket endpoint; Vercel supports WebSockets on Functions, but each connection is bounded by the Function's maximum duration.

## 1. Create and initialize PostgreSQL

Use your existing Supabase project. In its dashboard, open **Connect** and copy the **Shared Pooler → Transaction** connection string (port `6543`) for Vercel. The backend uses SQLAlchemy's `NullPool` on Vercel, as recommended for Supabase transaction pooling. Keep the database password private. [Supabase's SQLAlchemy guidance](https://supabase.com/kb/troubleshooting/using-sqlalchemy-with-supabase-FUqebT).

BolSaathi creates its tables in a separate PostgreSQL schema named `bolsaathi`, so its table names won't collide with existing tables in `public`.

From PowerShell, initialize the schema and seed the demo catalogue once. Replace the value with your database URL:

```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
$env:DATABASE_SCHEMA = "bolsaathi"
.venv\Scripts\python -c "from app.bootstrap import initialize; initialize()"
Remove-Item Env:DATABASE_URL
Remove-Item Env:DATABASE_SCHEMA
```

For this one-time migration, use Supabase's **Direct connection** string if your network supports IPv6, or its **Session Pooler** string (port `5432`) otherwise. Do not use the transaction-pooler URL for schema migration. Replace the example URL with the corresponding Supabase connection string and URL-encode special characters in the password. If `backend/.env` exists, the PowerShell environment variables override its database settings during initialization. Keep the real URL out of Git. [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres).

## 2. Push the repository to GitHub

Commit and push the project to a Git repository that your Vercel account can access. Do not commit `.env` files or paste secrets into source files.

## 3. Deploy the backend

1. In Vercel, select **Add New → Project** and import the repository.
2. Set **Root Directory** to `backend`.
3. Keep framework detection enabled. Vercel should detect FastAPI from `app/main.py`.
4. In **Project Settings → Environment Variables**, add these for Production:

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | Supabase **Shared Pooler → Transaction** URI (port `6543`) |
   | `DATABASE_SCHEMA` | `bolsaathi` |
   | `GEMINI_API_KEY` | Your Gemini API key |
   | `GEMINI_MODEL` | `gemini-3.8-live` |
   | `LOG_DIR` | `/tmp/bolsaathi-logs` |
   | `VOICE_TIMEOUT_SECONDS` | `270` |

5. Deploy the project and copy its production URL, for example `https://bolsaathi-api.vercel.app`.

The Function duration is set to 300 seconds for compatibility with Vercel Hobby. The voice session is set to end at 270 seconds so it can close cleanly before the platform limit. If your plan permits a longer duration, raise `maxDuration` in `backend/vercel.json` and set `VOICE_TIMEOUT_SECONDS` below that limit.

## 4. Deploy the frontend

1. Add another Vercel project from the same repository.
2. Set **Root Directory** to `frontend`.
3. Keep the Vite build settings: build command `npm run build`, output directory `dist`.
4. Add this Production environment variable before deploying:

   | Name | Value |
   |---|---|
   | `VITE_API_ORIGIN` | Your backend URL from step 3, with no trailing slash |

5. Deploy and copy the frontend's production URL.

Vite embeds `VITE_API_ORIGIN` at build time. If you change it later, redeploy the frontend.

## 5. Allow the frontend to call the backend

In the backend Vercel project, add this Production environment variable:

```text
CORS_ORIGINS=["https://YOUR-FRONTEND.vercel.app"]
```

Use the exact frontend origin, with no trailing slash. If you attach a custom domain, include both origins in the JSON array, for example `["https://shop.example.com","https://YOUR-FRONTEND.vercel.app"]`. Redeploy the backend after changing this value. The same setting also allows the voice WebSocket's browser Origin.

## 6. Verify

- Open the frontend URL on a phone or resize your browser to a phone width. The voice-first layout is the default.
- Open `https://YOUR-BACKEND.vercel.app/api/v1/health`; it should report `status: ok` and `voice_configured: true`.
- Allow microphone access and start a voice conversation over the frontend's HTTPS URL.
- Add an item to the basket and refresh the page. The basket should remain because it is stored in PostgreSQL.

This is a public demo with guest sessions and simulated orders. It does not include user accounts or rate limiting; don't enter real payment or sensitive personal information.

## Notes

- Vercel's Python runtime supports FastAPI, and the current Vercel Functions platform supports WebSockets. Connections end at the Function duration limit, so the frontend may need to reconnect during a long session.
- Do not use the local SQLite database for deployment: function files are not persistent across invocations. Use PostgreSQL via a managed database integration.
- Set the Gemini key only in the backend project's Environment Variables. Do not use a `VITE_` prefix for secrets.

References: [Vercel FastAPI guide](https://vercel.com/kb/guide/ship-a-fastapi-app-on-vercel), [WebSocket support](https://vercel.com/changelog/websocket-support-is-now-generally-available), [Function duration limits](https://vercel.com/docs/functions/configuring-functions/duration), [Function filesystem](https://vercel.com/docs/functions/runtimes), [Supabase serverless drivers](https://supabase.com/docs/guides/database/connecting-to-postgres/serverless-drivers), [Supabase SQLAlchemy guidance](https://supabase.com/kb/troubleshooting/using-sqlalchemy-with-supabase-FUqebT).

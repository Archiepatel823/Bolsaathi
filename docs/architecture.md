# Architecture and migration decision

The checkout contained deleted files from a prior monolithic Wispr prototype. This implementation replaces it with a local React/TypeScript + FastAPI application. Breaking changes: versioned `/api/v1` endpoints, server-issued guest credentials, normalized SQLAlchemy schema, native Gemini Live instead of transcription uploads. Old databases are not compatible; keep any old database separately and initialize a new one.

React captures mono PCM via AudioWorklet → authenticated FastAPI WebSocket → official Google GenAI async Live session. Gemini function calls enter the same validated dispatch/service layer as REST. Only repositories/services access SQLAlchemy. Browser playback schedules 24 kHz PCM and clears queued audio on interruption.

Each commerce dispatch runs in a worker thread with a short database transaction. SQLite acquires an immediate write lock; PostgreSQL uses a session row lock and conditional inventory updates. No transaction is held while waiting for Gemini or the user. Guest bearer tokens are hashed in storage. Orders belong to shopping sessions. Confirmation proposals bind an action to a snapshot and expire after five minutes; orders can execute through a separate browser confirmation or explicit user input observed after final-summary playback. Gemini cannot confirm its own proposals: the voice tool requires independent per-connection consent. Cancellation and return proposals still use the button.

The demo has no payments, shipping integration or real refunds. Inventory is decremented on confirmed checkout, restored on cancellation, and not restocked merely on a return request. Delivery is explicitly simulated by the user before requesting a return.

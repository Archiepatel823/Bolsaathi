# REST and voice protocol

Base: `/api/v1`. Successful REST responses are `{ "data": ... }`; failures are `{ "error": { "message": "..." } }`. Money is integer paise. OpenAPI is available at `/docs` while the backend runs.

First `POST /sessions` returns `{data:{token}}`. Send `Authorization: Bearer <token>` on commerce requests. The token is a guest credential, not a user ID. Mutations accept an optional `Idempotency-Key` (max 100 characters). Reuse the same key only for an identical retry; conflicting reuse returns 409.

| Method / path | Input / purpose |
|---|---|
| GET /health | Service configuration status (does not probe Gemini or DB) |
| POST /sessions | Issue a new guest credential and persistent basket |
| GET /products | `q`, optional `size`, `cheapest` query parameters |
| GET /products/{product_id} | Product's active variants |
| GET /cart | Current lines and server total |
| POST /cart/items | `{variant_id, quantity}` increments packs |
| PATCH /cart/items/{variant_id} | `{quantity}` sets total packs |
| DELETE /cart/items/{variant_id} | Remove line (path uses variant ID, not cart-item ID) |
| DELETE /cart | Clear basket |
| POST /orders | 202; create order confirmation proposal |
| GET /orders | Session-owned history |
| GET /orders/{order_id} | Order and immutable line snapshots |
| POST /orders/{order_id}/cancel | 202; create cancellation proposal |
| POST /orders/{order_id}/simulate-delivery | Explicit demo state transition |
| POST /orders/{order_id}/returns | `{reason}`; 202 return proposal |
| GET /orders/{order_id}/returns | Persistent simulated return status |
| POST /confirmations | `{confirmation_id}` executes the reviewed proposal once |

Status codes: 400 invalid business input, 401 unknown/missing session, 404 missing or unowned resource, 409 stock/status/stale-confirmation conflict, 422 schema validation, 500 sanitized unexpected failure. Framework routing errors may use FastAPI's standard `detail` envelope.

## WebSocket `/api/v1/voice/session`

The browser Origin must match `CORS_ORIGINS`. Never put tokens in query strings. Within 10 seconds, send text JSON `{ "type":"auth", "token":"<guest credential>" }`. After the server reports listening, stream binary **mono signed little-endian PCM16 at 16 kHz**, typically 4096 bytes per chunk; maximum 16384 bytes. No WAV headers, WebM or compressed media.

Client JSON controls: `{type:"text", text:"..."}` (max 2000 characters), `{type:"audio_end"}` (flush/end an audio segment). Closing the socket releases the microphone and Gemini connection. A new socket authenticates with the same token and resumes if the backend retains a valid handle.

Server messages:

| Type | Fields / handling |
|---|---|
| state | `state`: listening, processing or reconnecting; optional `resumed` |
| audio | `data`: base64 PCM16, `sample_rate`: 24000; queue sequential playback |
| transcript | `role`: user/assistant, `text`: incremental fragment |
| interrupted | Immediately discard all queued/playing output audio |
| turn_complete | Model turn finished; wait for playback queue to drain before listening indicator |
| tool_result | `name`, `ok`, `data` or `error`; refresh cart/catalogue/orders and show confirmation when present |
| error | Sanitized `message`; stop capture and offer reconnect |

All 24 commerce/demo tools are generated from strict Pydantic argument schemas. `confirm_action` and `simulate_delivery` are intentionally absent from Gemini's tool list. An AI tool cannot pass a guest token or arbitrary database query. Function responses preserve Google's call IDs. Exact tool-call retries return persistent receipts. Interrupted already-committed cart edits remain committed; they are not silently reversed.

Transport is bounded by a 15-minute application timeout, 20 simultaneous voice connections per process, one per guest, a 64 KiB browser outgoing-buffer cap, and a 90-second playback queue cap. Browser playback runs slightly faster than real time to reduce queued delay. Provider GoAway messages trigger bounded resumption attempts. Unexpected provider disconnects stop the session and expose manual reconnect; no uncertain user audio is replayed automatically.

New checkout, coupon, review, tracking and support endpoints, plus the `review_ready` WebSocket consent control, are documented in [demo walkthrough](demo-walkthrough.md). Order proposals require delivery details and a coupon decision; incomplete checkout returns `checkout_required` instead of a confirmation ID.

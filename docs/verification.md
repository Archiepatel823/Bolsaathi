# Verification record

## Expanded demo update (2026-11-29)

- 38 backend tests pass, including additive migration preservation, eligible/best coupon arithmetic, address/quote invalidation, review upsert, stage transitions, complaint ownership, exact voice-confirmation consent and bounded catalogue query count.
- Six Chrome browser scenarios pass after correcting test selectors: manual checkout/cancellation/five-stage delivery/returns, mobile layout, desktop layout, microphone error handling, reviews/support resolution, and single-request cart edits.
- TypeScript and production build pass; Alembic reports no schema drift on the local test database. Final checkout screenshot visually inspected.
- Read-only Supabase verification found revision `0002`, no missing ORM columns, 24 products, 48 variants and 72 reviews. No remote migration or seed was executed during this verification.
- Live multilingual audio was not exercised for this update. New checkout speech, comparison wording and live recognition of confirmation phrases still need a microphone demonstration.

The following records describe the original prototype baseline.

Development environment: Windows, Python 3.13, Node 24. Verification performed 2026-11-29.

- Backend automated suite: 27 passing tests covering normalization, product variant filtering, cart operations, stock validation, checkout/cancellation/returns, authorization boundaries, confirmation expiry/staleness, replay protection, concurrent confirmation, persistence/snapshots, REST and mocked Gemini event streams.
- Alembic upgrade and idempotent demo seed completed. `alembic check`: no new upgrade operations detected.
- React TypeScript compilation and Vite production build passed.
- Chrome desktop workflows passed: add, review, confirm, cancel, reload persistence, simulate delivery, request return and retrieve return status.
- Mobile search/layout test passed at 390 px; no horizontal overflow. Desktop and mobile screenshots inspected.
- Four Chrome browser tests passed in total, including fake-device microphone capture, WebSocket authentication and graceful missing-key shutdown back to Microphone off. This is an error-path check, not a live speech test.
- Four rotating primary log files generated and populated: app.log, info.log, debug.log, warn.log.
- Vite upgraded to 6.4.6 after dependency advisory review; npm reported zero vulnerabilities.

Not verified: real Gemini connection, Hindi/English/Hinglish recognition from actual audio, natural voice response quality, real-device microphone/playback latency, PostgreSQL, public-host deployment. No provider credentials or speech recordings were supplied. The opt-in harness and test matrix are documented in voice-verification.md.

One non-failing upstream deprecation warning appears in Starlette's TestClient for the AnyIO BlockingPortal alias. No application test failed.

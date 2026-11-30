# Docker, languages and saved delivery details

Implemented: separate Docker build contexts with secret-excluding allowlists; nginx frontend and REST/WebSocket proxy; persistent SQLite volume; health-gated startup; optional root environment example; repeatable migrations and seed. Compose uses a separate database and never defaults to a developer's Supabase connection.

Backend tests cover startup without any .env or key, repeated seed/migration, missing-key WebSocket behavior, saved-address reconfirmation after placing an order, replacement-address quote invalidation, persisted Gujarati/Marathi preferences, refusing unrequested language changes, and comparison ranking/stock rules. Migration tests retain legacy orders through revision 0003.

Browser checks cover the language selector persisting after reload, blocking the second order until reuse/change is chosen, saved details appearing in final review, and the existing shopping/support/review journeys.

Docker build/runtime verified on 2026-11-30: both images built with BuildKit, the backend passed its health check, and nginx served the React app and proxied the API at port 3000 (HTTP 200). No Gemini key was configured. The no-env entrypoint initialization is also tested separately on Python 3.13.

Windows troubleshooting: if Docker cannot find Compose/buildx after installation on another drive, register the installed `resources/cli-plugins` directory in Docker's `cliPluginsExtraDirs` configuration, preserving existing settings. Explicit cache/virtual-environment exclusions in `.dockerignore` prevent unreadable local development directories from entering the build context. Do not delete application data or relax folder permissions to build an image.

Live microphone evaluation still required with a configured Gemini account:

1. Select Gujarati, ask for atta, then mention an English brand. Replies should stay Gujarati; all returned brands should include price, pack size, stars and count.
2. Ask explicitly to switch to Marathi; reconnect and verify Marathi remains selected.
3. Try Nimadi with a native speaker. Record comprehension failures; the assistant should ask for a preferred alternative instead of substituting Hindi silently.
4. Finish an order, add another item and ask to order again. Hear saved name/address, choose change, provide replacements, and verify final spoken and visual details match.
5. Compare equal pack sizes and verify the recommendation matches backend ratings. No brand should be added without the user's choice.

Native audio remains model-mediated, so prompt and protocol tests do not prove real-world accent or dialect accuracy. Voice checkout retains its explicit confirmation phrase guard; if a local-language phrase is not recognized, use the Confirm button or the exact phrase “confirm order”.

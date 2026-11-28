# BolSaathi project rules

- Voice and text input must work with Hindi, English, Hinglish, and natural Hindi/English code switching. Do not model Hinglish as a separate transcription language code. Keep the Hindi and English voice hints/vocabulary in the Wispr path and preserve mixed-language wording through the assistant pipeline.
- Keep user facing replies short, patient, and suitable for older adults. Use the language the person used when the AI is configured; keep the demo fallback clearly identified and useful for the supported sample commands.
- Keep provider credentials on the backend. Validate tool arguments and catalogue state on the server. Never let Gemini run SQL directly.
- Require a separate explicit confirmation for demo orders, cancellations, and returns. Never claim real payment, delivery, or refunds.
- Treat SQLite as a local fallback and `DATABASE_URL` PostgreSQL as the hosted persistence option. Recalculate totals and check stock in the backend.
- Keep the app deployable: exact CORS origins, bounded requests, useful sanitized errors, no committed secrets, and responsive accessible controls.
- Before completing implementation changes, run the backend workflow tests and frontend production build when the environment permits. Report any external integration that could only be tested with mocks or credentials.

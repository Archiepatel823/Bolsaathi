# Voice verification and known limits

**Actual Hindi/English/Hinglish audio accuracy has not been measured in this workspace.** No API credential or real speech fixtures were supplied. Mock tests validate tool schemas, normalization, multi-turn event receiving, interruptions, audio routing and function responses. They do not prove that Gemini hears, extracts or clarifies a real utterance correctly.

Official documentation checked 2026-11-29: [Live SDK quickstart](https://aistudio.google.com/docs/live-api/get-started-sdk), [audio formats and transcripts](https://aistudio.google.com/docs/live-api/capabilities), [session resumption](https://aistudio.google.com/docs/live-api/session-management). Documented default `gemini-3.8-live`; input PCM16 mono 16 kHz and output PCM16 24 kHz. The installed official SDK accepts the session/tool schemas. Provider authorization and model availability remain unverified until a real connection.

## Real audio evaluation (uses quota)

1. Configure the backend API key and initialize/seed a **disposable** database.
2. Copy `backend/tests/audio-manifest.example.json` into a private fixture folder.
3. Record each listed utterance as mono 16-bit 16 kHz WAV, named as in the manifest. Include natural regional accents, pauses, code switching and background noise. Do not substitute a typed prompt for the audio.
4. From `backend`, run:

```powershell
.venv/Scripts/python scripts/test_live_audio.py --manifest C:/path/to/fixtures/audio-manifest.example.json --output live-audio-results.json
```

5. Review tool arguments, pack size versus quantity, assistant transcripts and clarifications. The script fails missing/forbidden tool assertions. Human review is still required for semantic correctness, natural language and unsupported claims. It creates fresh persistent demo guest sessions and may mutate their carts; it cannot confirm orders.
6. In the browser, test barge-in while audio is playing, microphone denial, API errors, network drop/reconnect, two tabs, a changed basket during confirmation, and the full confirmed order/cancel/return paths.

Minimum acceptance cases are included in the manifest: Hindi 500 ml milk, English 500 ml milk, Hinglish Amul milk, cart inquiry, ambiguous “Do aur packet”, cancellation without an identified order, and a multi-turn brand/size clarification. Extend with “Do aadha litre doodh” and verify **two 500 ml packs**, never one 1 L pack.

Order checkout now supports explicit spoken confirmation after the final summary, as described in demo-walkthrough.md. Cancellation and returns require a confirmation button. Test live recognition of the explicit confirmation phrases before demonstrating them. Hindi UI translations are limited to key voice and confirmation cues; conversation language is handled by Gemini. Browser font loading may fall back to system fonts offline. Microphone capture requests a 16 kHz AudioContext; its AudioWorklet resamples if the browser provides a different rate. Headphones reduce speaker echo and unintended interruption.

Conversation restoration depends on valid provider handles, which are kept only in server memory. Manual reconnect after an unexpected provider failure does not resend uncertain audio. Unfinished utterances may need repeating. Transcripts are incremental and provisional, not a durable audit of user consent.

import asyncio
import base64
import json
import logging
import time
from contextlib import AsyncExitStack, asynccontextmanager
from google.genai.errors import APIError
from google.genai import types
from fastapi import WebSocket, WebSocketDisconnect
from app.core.config import settings
from app.core.exceptions import DomainError
from app.services.commerce import dispatch, token_hash
from app.voice.gemini_client import client, config
from app.voice.tools import execute_tool
from app.voice.consent import VoiceConsent

log = logging.getLogger('bolsaathi')


def provider_failure(exc):
    # Classify internally, but never expose raw provider messages or credentials.
    detail = str(exc).lower()
    code = getattr(exc, 'code', None)
    if code == 429 or 'quota' in detail or 'resource_exhausted' in detail:
        return 'Gemini voice quota or rate limit reached. Check your Gemini project quota and try again later.'
    if code in (401, 403) or 'api key not valid' in detail:
        return 'Gemini rejected authentication or access. Check the configured key and its project permissions.'
    if code == 404 or 'model not found' in detail:
        return 'The configured Gemini voice model is unavailable to this project. Check GEMINI_MODEL and model access.'
    if code in (500, 503, 1011, 1013):
        return 'Gemini voice is temporarily unavailable. Please reconnect shortly.'
    return 'Gemini could not open or continue the voice session. Please reconnect; your cart is saved.'


class VoiceManager:
    def __init__(self):
        self.handles = {}
        self.active = set()

    async def run(self, ws: WebSocket):
        if ws.headers.get('origin') not in settings.cors_origins:
            log.warning('Voice origin rejected origin=%r; check CORS_ORIGINS', (ws.headers.get('origin') or '')[:200])
            await ws.close(code=1008); return
        await ws.accept()
        key = None
        try:
            raw = await asyncio.wait_for(ws.receive_text(), 10)
            if len(raw) > 1024: raise DomainError('Invalid authentication message.')
            hello = json.loads(raw)
            token = hello.get('token', '')
            if hello.get('type') != 'auth' or not isinstance(token, str): raise DomainError('Authentication required.', 401)
            await asyncio.to_thread(dispatch, token, 'get_cart', {})
            if 'language' in hello:
                previous = await asyncio.to_thread(dispatch, token, 'get_language_preference', {})
                await asyncio.to_thread(dispatch, token, 'set_response_language', {'language': hello['language'], 'user_requested_change': True})
                if previous['language'] != hello['language']:
                    self.handles.pop(token_hash(token), None)
            if not settings.gemini_api_key: raise DomainError('Voice is not configured. Set GEMINI_API_KEY in the backend environment and restart it. Shopping still works.', 503)
            candidate = token_hash(token)
            if candidate in self.active: raise DomainError('Voice is already active in another tab.', 409)
            if len(self.active) >= 20: raise DomainError('Voice is busy. Try again shortly.', 429)
            key = candidate
            self.active.add(key)
            self.handles = {k: v for k, v in self.handles.items() if v[1] > time.monotonic()}
            async with asyncio.timeout(settings.voice_timeout_seconds):
                await self.bridge(ws, token, key)
        except WebSocketDisconnect:
            log.info('Voice browser disconnected')
        except (DomainError, TimeoutError, ValueError) as exc:
            message = exc.message if isinstance(exc, DomainError) else 'Voice session ended or received an invalid message. Please reconnect.'
            log.warning('Voice stopped type=%s', type(exc).__name__)
            await self.error(ws, message)
        except APIError as exc:
            log.warning('Gemini API failure code=%s', exc.code)
            await self.error(ws, provider_failure(exc))
        except Exception as exc:
            # Provider exception messages may contain credentials or transcripts: log type only.
            log.warning('Gemini connection failed type=%s', type(exc).__name__)
            await self.error(ws, 'Voice connection failed. Check the API key, model access and quota, then reconnect.')
        finally:
            if key: self.active.discard(key)
            try: await ws.close()
            except RuntimeError: pass

    async def error(self, ws, message):
        try: await ws.send_json({'type': 'error', 'message': message})
        except (RuntimeError, WebSocketDisconnect): pass

    @asynccontextmanager
    async def connect(self, sdk, key, language):
        handle = self.handles.get(key, (None, 0))[0]
        async with AsyncExitStack() as stack:
            try:
                live = await stack.enter_async_context(sdk.aio.live.connect(model=settings.gemini_model, config=config(handle, language)))
            except APIError as exc:
                if not handle or exc.code not in (400, 404, 1008):
                    raise
                # A rejected resumption token must not trap every subsequent reconnect.
                self.handles.pop(key, None)
                log.info('Saved voice session rejected; opening a fresh session code=%s', exc.code)
                live = await stack.enter_async_context(sdk.aio.live.connect(model=settings.gemini_model, config=config(None, language)))
                handle = None
            yield live, bool(handle)

    async def bridge(self, ws, token, key):
        sdk = client()
        consent = VoiceConsent()
        try:
            for attempt in range(4):
                handle = self.handles.get(key, (None, 0))[0]
                preference = await asyncio.to_thread(dispatch, token, 'get_language_preference', {})
                async with self.connect(sdk, key, preference['language']) as (live, resumed):
                    log.info('Gemini session connected')
                    await ws.send_json({'type': 'state', 'state': 'listening', 'resumed': resumed})
                    sender = asyncio.create_task(self.send(ws, live, consent))
                    receiver = asyncio.create_task(self.receive(ws, live, token, key, consent))
                    try:
                        done, _ = await asyncio.wait([sender, receiver], return_when=asyncio.FIRST_COMPLETED)
                        for task in done: task.result()
                    finally:
                        for task in (sender, receiver): task.cancel()
                        await asyncio.gather(sender, receiver, return_exceptions=True)
                await ws.send_json({'type': 'state', 'state': 'reconnecting'})
                await asyncio.sleep(min(2 ** attempt, 4))
            raise DomainError('Session connection limit reached. Please reconnect.')
        finally:
            await sdk.aio.aclose()
            log.info('Gemini session closed')

    async def send(self, ws, live, consent=None):
        while True:
            event = await ws.receive()
            if event['type'] == 'websocket.disconnect': raise WebSocketDisconnect()
            if event.get('bytes') is not None:
                audio = event['bytes']
                if not audio or len(audio) > 16384 or len(audio) % 2: raise DomainError('Audio must be 16-bit mono PCM, 16 kHz, in small chunks.')
                await live.send_realtime_input(audio=types.Blob(data=audio, mime_type='audio/pcm;rate=16000'))
            else:
                raw = event.get('text', '')
                if len(raw) > 4096: raise DomainError('Message too large.')
                message = json.loads(raw)
                if message.get('type') == 'text' and isinstance(message.get('text'), str) and 0 < len(message['text']) <= 2000:
                    if consent: consent.observe(message['text'])
                    await live.send_realtime_input(text=message['text'])
                elif message.get('type') == 'review_ready' and consent:
                    consent.reviewed(message.get('confirmation_id'))
                elif message.get('type') == 'audio_end':
                    await live.send_realtime_input(audio_stream_end=True)
                else: raise DomainError('Unsupported voice message.')

    async def receive(self, ws, live, token, key, consent=None):
        while True:  # SDK receive iterator ends at each turn, not at the conversation.
            async for event in live.receive():
                if event.session_resumption_update:
                    update = event.session_resumption_update
                    if update.resumable and update.new_handle:
                        self.handles[key] = (update.new_handle, time.monotonic() + 7200)
                if event.go_away: return
                content = event.server_content
                if content:
                    if content.interrupted: await ws.send_json({'type': 'interrupted'})
                    for role, transcript in [('user', content.input_transcription), ('assistant', content.output_transcription)]:
                        if transcript and transcript.text:
                            if role == 'user' and consent: consent.observe(transcript.text)
                            await ws.send_json({'type': 'transcript', 'role': role, 'text': transcript.text})
                            if role == 'user': await ws.send_json({'type': 'state', 'state': 'processing'})
                    if content.model_turn:
                        for part in content.model_turn.parts or []:
                            if part.inline_data and part.inline_data.data:
                                await ws.send_json({'type': 'audio', 'data': base64.b64encode(part.inline_data.data).decode(), 'sample_rate': 24000})
                    if content.turn_complete:
                        await ws.send_json({'type': 'turn_complete'})
                        if consent: consent.text = ''
                if event.tool_call:
                    for call in event.tool_call.function_calls:
                        result = await execute_tool(token, call, consent)
                        if consent and result.get('data', {}).get('action') == 'place_order':
                            consent.propose(result['data']['confirmation_id'])
                        await live.send_tool_response(function_responses=types.FunctionResponse(id=call.id, name=call.name, response=result))
                        await ws.send_json({'type': 'tool_result', 'name': call.name, **result})

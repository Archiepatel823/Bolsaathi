import logging
from contextlib import asynccontextmanager
from uuid import uuid4
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from app.core.config import settings
from app.core.logging import configure_logging, request_id
from app.core.exceptions import DomainError
from app.api.routes import router
from app.voice.session_manager import VoiceManager

log = logging.getLogger('bolsaathi')


@asynccontextmanager
async def lifespan(app):
    configure_logging()
    app.state.voice = VoiceManager()
    log.info('BolSaathi starting; demo commerce enabled')
    log.debug('Application initialized')
    if not settings.gemini_api_key: log.warning('Gemini key missing; voice unavailable')
    yield
    log.info('BolSaathi stopped')


app = FastAPI(title='BolSaathi', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'], allow_headers=['Authorization', 'Content-Type', 'Idempotency-Key'])
app.include_router(router)


@app.middleware('http')
async def request_context(request: Request, call_next):
    rid = uuid4().hex
    marker = request_id.set(rid)
    try:
        origin = request.headers.get('origin')
        if origin and origin not in settings.cors_origins:
            log.warning('Browser origin not allowed by CORS origin=%r; check CORS_ORIGINS', origin[:200])
        response = await call_next(request)
        response.headers['X-Request-ID'] = rid
        response.headers['X-Content-Type-Options'] = 'nosniff'
        log.log(logging.INFO if response.status_code < 400 else logging.WARNING, 'HTTP method=%s status=%s', request.method, response.status_code)
        return response
    finally: request_id.reset(marker)


@app.exception_handler(DomainError)
async def domain_error(request, exc):
    return JSONResponse({'error': {'message': exc.message}}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({'error': {'message': 'Invalid request. Check required fields and quantities.'}}, status_code=422)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    log.error('Unexpected application failure', exc_info=(type(exc), exc, exc.__traceback__))
    return JSONResponse({'error': {'message': 'Service temporarily unavailable. Please try again.'}}, status_code=500)


@app.get('/api/v1/health')
def health(): return {'data': {'status': 'ok', 'voice_configured': bool(settings.gemini_api_key), 'simulated_commerce': True}}


@app.websocket('/api/v1/voice/session')
async def voice(ws: WebSocket): await ws.app.state.voice.run(ws)

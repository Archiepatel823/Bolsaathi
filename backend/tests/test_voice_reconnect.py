import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
import pytest
from google.genai.errors import APIError
from app.voice.session_manager import VoiceManager, provider_failure


def test_rejected_resume_retries_fresh_once():
    async def scenario():
        manager = VoiceManager()
        manager.handles['session'] = ('expired-handle', 9999999999)
        calls = []
        @asynccontextmanager
        async def connect(**kwargs):
            handle = kwargs['config'].session_resumption.handle
            calls.append(handle)
            if handle: raise APIError(1008, 'Resumption handle expired')
            yield 'live'
        sdk = SimpleNamespace(aio=SimpleNamespace(live=SimpleNamespace(connect=connect)))
        async with manager.connect(sdk, 'session', 'Gujarati') as (live, resumed):
            assert live == 'live' and not resumed
        assert calls == ['expired-handle', None]
        assert 'session' not in manager.handles
    asyncio.run(scenario())


def test_quota_failure_is_not_retried_or_leaked():
    async def scenario():
        manager = VoiceManager()
        manager.handles['session'] = ('saved', 9999999999)
        calls = []
        @asynccontextmanager
        async def connect(**kwargs):
            calls.append(1)
            raise APIError(429, 'quota secret-test-key')
            yield
        sdk = SimpleNamespace(aio=SimpleNamespace(live=SimpleNamespace(connect=connect)))
        with pytest.raises(APIError) as error:
            async with manager.connect(sdk, 'session', 'Gujarati'): pass
        assert len(calls) == 1
        assert 'quota' in provider_failure(error.value)
        assert 'secret-test-key' not in provider_failure(error.value)
    asyncio.run(scenario())

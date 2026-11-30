"""Exercise the Docker entrypoint's initialization from a checkout without .env."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_no_env_bootstrap_is_repeatable(tmp_path):
    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / 'app', tmp_path / 'app', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy(root / 'alembic.ini', tmp_path / 'alembic.ini')
    env = {k: v for k, v in os.environ.items() if k.upper() not in {
        'DATABASE_URL', 'DATABASE_SCHEMA', 'GEMINI_API_KEY', 'AGENT_INSTRUCTION_FILE', 'LOG_DIR', 'CORS_ORIGINS'}}
    script = '''
from app.bootstrap import initialize
initialize()
initialize()
from app.core.config import settings
assert not settings.gemini_api_key
from app.main import app
from fastapi.testclient import TestClient
with TestClient(app) as client:
    assert client.get('/api/v1/health').json()['data']['voice_configured'] is False
    token = client.post('/api/v1/sessions').json()['data']['token']
    headers = {'Authorization': 'Bearer ' + token}
    products = client.get('/api/v1/products', headers=headers).json()['data']['products']
    assert len(products) == 48
    with client.websocket_connect('/api/v1/voice/session', headers={'origin': 'http://localhost:5173'}) as ws:
        ws.send_json({'type': 'auth', 'token': token, 'language': 'Gujarati'})
        assert 'Voice is not configured' in ws.receive_json()['message']
'''
    result = subprocess.run([sys.executable, '-c', script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr

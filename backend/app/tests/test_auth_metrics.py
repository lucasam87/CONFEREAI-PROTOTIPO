import json
import pytest
from fastapi.testclient import TestClient

# Import app and metrics module under test
from app.main import app as fastapi_app
import app.api.metrics as metrics_module


client = TestClient(fastapi_app)


def test_rejects_without_token_when_teacher_tokens_set():
    # Configurar mapping TEACHER_TOKENS no módulo para forçar validação
    metrics_module.TEACHER_TOKENS = json.dumps({"TCH001": "tok1"})

    payload = {
        'timestamp': '2025-11-07T12:30:15Z',
        'teacher_id': 'TCH001',
        'metrics': {'posture_score': 0.5}
    }

    r = client.post('/metrics', json=payload)
    assert r.status_code == 401


def test_accepts_with_correct_token_for_teacher():
    metrics_module.TEACHER_TOKENS = json.dumps({"TCH001": "tok1"})

    payload = {
        'timestamp': '2025-11-07T12:30:15Z',
        'teacher_id': 'TCH001',
        'metrics': {'posture_score': 0.6}
    }

    headers = {'Authorization': 'Bearer tok1'}
    r = client.post('/metrics', json=payload, headers=headers)
    assert r.status_code == 200
    assert r.json().get('status') == 'ok'


def test_rejects_when_token_does_not_match_teacher():
    metrics_module.TEACHER_TOKENS = json.dumps({"TCH001": "tok1", "TCH002": "tok2"})

    payload = {
        'timestamp': '2025-11-07T12:30:15Z',
        'teacher_id': 'TCH002',
        'metrics': {'posture_score': 0.6}
    }

    # Send token for TCH001 but payload says TCH002
    headers = {'Authorization': 'Bearer tok1'}
    r = client.post('/metrics', json=payload, headers=headers)
    assert r.status_code == 401


def test_accepts_global_api_token_when_teacher_tokens_not_set():
    # Simulate API_TOKEN single-token mode
    metrics_module.TEACHER_TOKENS = None
    metrics_module.API_TOKEN = 'global123'

    payload = {
        'timestamp': '2025-11-07T12:30:15Z',
        'teacher_id': 'ANY',
        'metrics': {'posture_score': 0.7}
    }

    headers = {'Authorization': 'Bearer global123'}
    r = client.post('/metrics', json=payload, headers=headers)
    assert r.status_code == 200

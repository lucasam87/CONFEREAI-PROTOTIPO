"""Endpoint POST /metrics
Recebe JSON do agente e grava no buffer Redis (lista chamada 'metrics_buffer').
"""
from fastapi import APIRouter, Request, HTTPException
import os
import json
import redis

router = APIRouter()

# Ler token(s) de API: suporte a TEACHER_TOKENS como JSON map {teacher_id: token}
API_TOKEN = os.getenv('API_TOKEN')
TEACHER_TOKENS = os.getenv('TEACHER_TOKENS')

REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379/0')
redis_client = redis.from_url(REDIS_URL)


def _load_teacher_tokens():
    """Retorna dict teacher_id->token. Prioriza TEACHER_TOKENS (JSON), senão usa API_TOKEN para compat.
    Se nada definido, retorna empty dict (modo permissivo para desenvolvimento).
    """
    if TEACHER_TOKENS:
        try:
            d = json.loads(TEACHER_TOKENS)
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    if API_TOKEN:
        # compatibilidade: token único sem map
        return {None: API_TOKEN}
    return {}


@router.post('/metrics')
async def receive_metrics(request: Request):
    teacher_tokens = _load_teacher_tokens()

    # Se teacher_tokens não estiver vazio, exigir token válido e coerente com teacher_id
    if teacher_tokens:
        auth = request.headers.get('authorization')
        if not auth or not auth.lower().startswith('bearer '):
            raise HTTPException(status_code=401, detail='invalid or missing authorization token')
        token = auth.split(' ', 1)[1]

        # Se mapeamento por teacher_id fornecido, validamos após ler body
        body = await request.json()
        if 'teacher_id' not in body or 'metrics' not in body:
            raise HTTPException(status_code=400, detail='teacher_id and metrics required')

        # Verificar token corresponde ao teacher_id
        # Primeiro, se TEACHER_TOKENS é um mapeamento com keys de teacher_id
        # Procurar match direto: teacher_tokens.get(teacher_id) == token
        teacher_id = body.get('teacher_id')
        # If mapping contains None -> fallback single-token mode
        expected_for_teacher = teacher_tokens.get(teacher_id)
        if expected_for_teacher:
            if token != expected_for_teacher:
                raise HTTPException(status_code=401, detail='token does not match teacher_id')
        else:
            # fallback: if single-token mode (key None) accept that token
            if teacher_tokens.get(None):
                if token != teacher_tokens.get(None):
                    raise HTTPException(status_code=401, detail='invalid token')
            else:
                # mapping provided but no token for this teacher
                raise HTTPException(status_code=401, detail='no token configured for teacher_id')

        # Tudo bem — gravar no buffer
        try:
            redis_client.rpush('metrics_buffer', json.dumps(body))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f'failed to write to buffer: {e}')

        return {'status': 'ok'}

    # Modo permissivo: sem tokens configurados
    body = await request.json()
    if 'teacher_id' not in body or 'metrics' not in body:
        raise HTTPException(status_code=400, detail='teacher_id and metrics required')

    try:
        redis_client.rpush('metrics_buffer', json.dumps(body))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'failed to write to buffer: {e}')

    return {'status': 'ok'}

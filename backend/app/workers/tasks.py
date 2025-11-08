"""Celery tasks: agregação periódica que lê do Redis e persiste no Postgres"""
from celery import Celery
import os
import json
import redis
from ..core.config import CELERY_BROKER_URL, CELERY_RESULT_BACKEND, REDIS_URL
from ..services.ai_integration import interpret_metrics
from ..core.database import SessionLocal, init_db
from ..models.session_metrics import SessionMetrics
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime

app = Celery('confereai', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)
redis_client = redis.from_url(REDIS_URL)

# Configuração do beat (agendador) — registra a tarefa aggregate_metrics para
# executar a cada 60 segundos quando executamos `celery -A app.workers.tasks beat`.
app.conf.beat_schedule = {
    'aggregate-every-60s': {
        'task': 'app.workers.tasks.aggregate_metrics',
        'schedule': 60.0,
    }
}
app.conf.timezone = 'UTC'

# Agendamento (beat): registrar schedule diretamente no app Celery definido aqui.
# Isso garante que ao rodar `celery -A app.workers.tasks beat` o scheduler saiba
# executar a task `aggregate_metrics` periodicamente sem configuração externa.
app.conf.beat_schedule = {
    'aggregate-every-60s': {
        'task': 'app.workers.tasks.aggregate_metrics',
        'schedule': 60.0,
    }
}

# Certificar que tabelas existem ao iniciar worker
try:
    init_db()
except Exception:
    pass


@app.task(name='app.workers.tasks.aggregate_metrics')
def aggregate_metrics():
    """Lê todos os itens do buffer Redis, agrega e chama a integração AI simulada.
    Persiste um registro SessionMetrics no PostgreSQL.
    """
    items = []
    try:
        # Pegar e limpar a lista: usar RPOPLPUSH não é necessário aqui, faremos lrange+del para simplicidade
        raw = redis_client.lrange('metrics_buffer', 0, -1)
        if not raw:
            return {'status': 'no_data'}
        # Remover a lista (consumimos tudo)
        redis_client.delete('metrics_buffer')
        for b in raw:
            try:
                items.append(json.loads(b))
            except Exception:
                continue

        # Agregação simples (média das métricas)
        aggregated = {'count': len(items), 'by_metric': {}}
        sums = {}
        for it in items:
            m = it.get('metrics', {})
            for k, v in m.items():
                sums.setdefault(k, 0.0)
                sums[k] += float(v or 0.0)
        for k, s in sums.items():
            aggregated['by_metric'][k] = s / aggregated['count']

        # Chamar AI (simulado)
        ai_res = interpret_metrics(aggregated)

        # Persistir
        db = SessionLocal()
        try:
            rec = SessionMetrics(
                teacher_id=items[0].get('teacher_id'),
                timestamp=datetime.utcnow(),
                aggregated_json=json.dumps(aggregated),
                engagement_score=ai_res.get('engagement_score'),
                summary_text=ai_res.get('summary')
            )
            db.add(rec)
            db.commit()
        except SQLAlchemyError as e:
            db.rollback()
            return {'status': 'db_error', 'error': str(e)}
        finally:
            db.close()

        return {'status': 'ok', 'aggregated': aggregated, 'ai': ai_res}
    except Exception as e:
        return {'status': 'error', 'error': str(e)}

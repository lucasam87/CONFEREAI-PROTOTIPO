from fastapi import APIRouter, HTTPException
from starlette.responses import StreamingResponse
import os
import time
import io
import json
import redis
from PIL import Image, ImageDraw
from datetime import datetime, timedelta
from ..core.database import SessionLocal
from ..models.session_metrics import SessionMetrics

router = APIRouter()

REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379/0')
redis_client = redis.from_url(REDIS_URL)


@router.get('/metrics/latest')
async def metrics_latest(teacher_id: str | None = None):
    """Retorna o último item no buffer Redis 'metrics_buffer'. Opcionalmente filtra por teacher_id."""
    try:
        raw = redis_client.lindex('metrics_buffer', -1)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'redis error: {e}')

    if not raw:
        return {'metrics': None}

    try:
        # redis returns bytes
        if isinstance(raw, bytes):
            payload = json.loads(raw.decode('utf-8'))
        else:
            payload = json.loads(raw)
    except Exception:
        return {'metrics': None}

    if teacher_id and payload.get('teacher_id') != teacher_id:
        # Não encontrado para esse teacher
        raise HTTPException(status_code=404, detail='no metrics for teacher_id')

    return payload



@router.get('/metrics/aggregated')
async def metrics_aggregated(minutes: int = 120, teacher_id: str | None = None):
    """Retorna uma série temporal com os agregados por registro em `session_metrics`.
    Parâmetros:
    - minutes: janela (padrão 120) que define o corte para buscar registros recentes.
    - teacher_id: opcional para filtrar por professor.
    """
    db = SessionLocal()
    try:
        cutoff = datetime.utcnow() - timedelta(minutes=minutes)
        q = db.query(SessionMetrics).filter(SessionMetrics.timestamp >= cutoff)
        if teacher_id:
            q = q.filter(SessionMetrics.teacher_id == teacher_id)
        rows = q.order_by(SessionMetrics.timestamp.asc()).all()

        series = []
        for r in rows:
            try:
                agg = json.loads(r.aggregated_json)
            except Exception:
                continue
            # cada entrada terá timestamp ISO + chaves das métricas (a partir de by_metric)
            entry = {"timestamp": r.timestamp.isoformat()}
            entry.update(agg.get('by_metric', {}))
            series.append(entry)

        return {"series": series}
    finally:
        db.close()


@router.get('/report/latest')
async def report_latest(teacher_id: str | None = None):
    """Retorna o último relatório textual (summary_text) e metadados do registro mais recente em `session_metrics`."""
    db = SessionLocal()
    try:
        q = db.query(SessionMetrics)
        if teacher_id:
            q = q.filter(SessionMetrics.teacher_id == teacher_id)
        r = q.order_by(SessionMetrics.timestamp.desc()).first()
        if not r:
            raise HTTPException(status_code=404, detail='no report available')

        return {
            "teacher_id": r.teacher_id,
            "timestamp": r.timestamp.isoformat(),
            "engagement_score": r.engagement_score,
            "summary_text": r.summary_text,
        }
    finally:
        db.close()


def _mjpeg_generator():
    """Gera frames JPEG simples em memória para simular uma stream MJPEG.
    Cada frame contém um timestamp e um ponto em movimento.
    """
    while True:
        # imagem simples
        img = Image.new('RGB', (640, 480), (245, 245, 245))
        d = ImageDraw.Draw(img)
        ts = time.strftime('%Y-%m-%d %H:%M:%S')
        d.text((10, 10), ts, fill=(0, 0, 0))

        # ponto em movimento
        x = (int(time.time() * 4) % 560) + 40
        d.ellipse((x, 220, x + 40, 260), fill=(220, 40, 40))

        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        frame = buf.getvalue()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n'
               b'Content-Length: ' + str(len(frame)).encode() + b'\r\n\r\n' + frame + b'\r\n')

        time.sleep(0.1)


@router.get('/video_feed')
def video_feed():
    """Stream MJPEG de exemplo. No MVP real isso deve ser substituído por frames
    gerados pelo pipeline do agent/MediaPipe (ou por um proxy que retransmita o MJPEG).
    """
    return StreamingResponse(_mjpeg_generator(), media_type='multipart/x-mixed-replace; boundary=frame')

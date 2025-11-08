from fastapi import APIRouter, HTTPException
from starlette.responses import StreamingResponse
import os
import time
import io
import json
import redis
from PIL import Image, ImageDraw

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

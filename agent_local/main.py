"""Agent local: entrypoint

Responsabilidades:
- Inicializar captura da câmera
- Processar frames com Mediapipe
- Enviar métricas JSON ao backend a cada 1s

Este arquivo é um esqueleto MVP com foco em privacidade: frames não são salvos.
"""
import time
import threading
from capture.camera_stream import CameraStream
from sender.api_client import APIClient

import os

API_URL = os.getenv('API_URL', 'http://backend:8000')
TEACHER_ID = os.getenv('TEACHER_ID', 'TCH001')


def run_agent():
    api = APIClient(api_url=API_URL)
    cam = CameraStream()

    try:
        for metrics in cam.stream_metrics(teacher_id=TEACHER_ID):
            # metrics is a dict suitable to send
            api.send_metrics(metrics)
            # api.send_metrics é síncrono; o agent envia a cada segundo dentro do generator
    except KeyboardInterrupt:
        print('Agent stopped')
    finally:
        cam.stop()


if __name__ == '__main__':
    run_agent()

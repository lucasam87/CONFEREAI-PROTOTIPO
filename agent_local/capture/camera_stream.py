"""Capture de câmera e integração com mediapipe_processor

O generator `stream_metrics` captura frames da webcam, processa com MediaPipe
(Pose, FaceMesh, Hands) e produz dicionários de métricas a cada 1s.
Frames NÃO são persistidos (privacidade).
"""
import time
import threading
import random
import cv2
from .mediapipe_processor import MediapipeProcessor


class CameraStream:
    def __init__(self, src=0, fps=15):
        self.src = src
        self.fps = fps
        self.running = True
        self.cap = cv2.VideoCapture(self.src)
        # configurar tamanho/codec se necessário
        self.processor = MediapipeProcessor()
        # Se a câmera não estiver disponível (por exemplo, dentro de um container
        # sem acesso a /dev/video0), ativamos um modo de simulação que gera
        # métricas sintéticas para permitir testes E2E.
        self.simulate = not self.cap.isOpened()

    def stream_metrics(self, teacher_id: str):
        """Generator que yielda métricas a cada ~1s.
        Yields: dict pronto para enviar ao backend.
        """
        last_send = time.time()
        prev_landmarks = None
        # Se estamos em modo simulate, geramos métricas fictícias periódicas.
        if self.simulate:
            while self.running:
                now = time.time()
                if now - last_send >= 1.0:
                    # Métricas sintéticas simples — mantemos o mesmo formato
                    metrics = {
                        'head_pose_confidence': round(random.uniform(0.3, 0.95), 2),
                        'num_hands_detected': random.choice([0, 1, 2]),
                        'attention_score': round(random.uniform(0.0, 1.0), 2),
                        'simulated': True,
                    }
                    payload = {
                        'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                        'teacher_id': teacher_id,
                        'metrics': metrics
                    }
                    yield payload
                    last_send = now
                time.sleep(0.1)
            return

        # Modo normal: usar câmera real
        while self.running and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.1)
                continue

            # Processar frame (extrai landmarks e calcula métricas)
            metrics = self.processor.process_frame(frame, prev_landmarks)
            prev_landmarks = metrics.get('raw_landmarks')

            # Remove dados brutos antes de enviar para preservar privacidade
            if 'raw_landmarks' in metrics:
                del metrics['raw_landmarks']

            # Fazer uma saída por segundo
            now = time.time()
            if now - last_send >= 1.0:
                payload = {
                    'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'teacher_id': teacher_id,
                    'metrics': metrics
                }
                yield payload
                last_send = now

            # Discard frame (não gravar em disco) e continue
            # Pequeno sleep para limitar uso de CPU
            time.sleep(max(0, 1.0 / self.fps))

    def stop(self):
        self.running = False
        try:
            self.cap.release()
        except Exception:
            pass

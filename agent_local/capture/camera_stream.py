"""Capture de câmera e integração com mediapipe_processor

O generator `stream_metrics` captura frames da webcam, processa com MediaPipe
(Pose, FaceMesh, Hands) e produz dicionários de métricas a cada 1s.
Frames NÃO são persistidos (privacidade).
"""
import os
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
        # Inicializa captura e processor
        # Tentaremos abrir a câmera usando múltiplos backends para evitar
        # problemas comuns do MSMF no Windows. Se um backend falhar, tentamos
        # o próximo automaticamente.
        self.cap = None
        self._open_capture()
        self.processor = MediapipeProcessor()

        # Comportamento: por padrão usamos o modo de simulação durante o
        # desenvolvimento. Para forçar uso da webcam (ex: em testes com hardware),
        # defina AGENT_USE_WEBCAM_ONLY=true no ambiente.
        force_webcam = os.getenv('AGENT_USE_WEBCAM_ONLY', 'false').lower() in ('1', 'true', 'yes')
        # Se não for forçado o uso da webcam, usamos simulação independentemente
        # da disponibilidade do dispositivo — isso simplifica desenvolvimento e CI.
        self.simulate = not force_webcam

        if force_webcam and (self.cap is None or not getattr(self.cap, 'isOpened', lambda: False)()):
            # Se não conseguiu abrir ainda, tentar reabrir algumas vezes
            retries = 5
            for i in range(retries):
                time.sleep(1)
                self._open_capture()
                if self.cap is not None and self.cap.isOpened():
                    break

            if self.cap is None or not self.cap.isOpened():
                # Não conseguimos abrir a câmera — comportamento configurável:
                fallback = os.getenv('AGENT_FALLBACK_TO_SIMULATE', 'true').lower() in ('1', 'true', 'yes')
                if fallback:
                    print('WARN: camera could not be opened, falling back to simulation (AGENT_FALLBACK_TO_SIMULATE=true)')
                    self.simulate = True
                else:
                    print('ERROR: AGENT_USE_WEBCAM_ONLY is true but camera could not be opened. Agent will stop.')
                    self.running = False
                    # keep simulate False so stream_metrics won't yield simulated data
                    self.simulate = False

    def _open_capture(self):
        """Tenta abrir a câmera usando diferentes backends (MSMF, DSHOW, WINRT).
        Imprime diagnósticos para ajudar no debug quando algo falha.
        """
        backends = [
            ('DEFAULT', None),
            ('MSMF', cv2.CAP_MSMF),
            ('DSHOW', cv2.CAP_DSHOW),
            ('WINRT', getattr(cv2, 'CAP_WINRT', None)),
        ]

        for name, backend in backends:
            try:
                if backend is None:
                    cap = cv2.VideoCapture(self.src)
                else:
                    cap = cv2.VideoCapture(self.src, backend)

                if cap is None:
                    print(f'capture: backend={name} -> cap is None')
                    continue

                # testar abertura e uma leitura rápida
                opened = cap.isOpened()
                read_ok = False
                if opened:
                    ret, _ = cap.read()
                    read_ok = bool(ret)

                print(f'capture: tried backend={name} opened={opened} read_ok={read_ok}')

                if opened and read_ok:
                    # sucesso: guardar cap e sair
                    self.cap = cap
                    return
                else:
                    try:
                        cap.release()
                    except Exception:
                        pass
            except Exception as e:
                print(f'capture: backend={name} raised {type(e).__name__} {e}')

        # se chegou aqui, não abriu em nenhum backend
        self.cap = cv2.VideoCapture(self.src)  # tentativa final (padrão)
        print('capture: all backends tried, final cap.isOpened=%s' % getattr(self.cap, 'isOpened', lambda: False)())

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
            # Logging opcional de diagnóstico para saber quando o MediaPipe detectou landmarks.
            # Ative definindo a variável de ambiente AGENT_DEBUG_LOG_LANDMARKS=true
            try:
                debug_landmarks = os.getenv('AGENT_DEBUG_LOG_LANDMARKS', 'false').lower() in ('1', 'true', 'yes')
            except Exception:
                debug_landmarks = False
            if debug_landmarks and isinstance(metrics, dict) and 'raw_landmarks' in metrics:
                rl = metrics.get('raw_landmarks') or {}
                pose_len = len(rl.get('pose', [])) if isinstance(rl.get('pose', []), list) else 0
                hands = rl.get('hands', {}) if isinstance(rl.get('hands', {}), dict) else {}
                left_len = len(hands.get('left', [])) if isinstance(hands.get('left', []), list) else 0
                right_len = len(hands.get('right', [])) if isinstance(hands.get('right', []), list) else 0
                face_len = len(rl.get('face', [])) if isinstance(rl.get('face', []), list) else 0
                print(f'LANDMARKS detected: pose={pose_len} left_hand={left_len} right_hand={right_len} face={face_len}')
            prev_landmarks = metrics.get('raw_landmarks')

            # Controle: incluir ou não raw_landmarks no payload (opcional, off por padrão)
            include_raw = os.getenv('AGENT_INCLUDE_RAW_LANDMARKS', 'false').lower() in ('1', 'true', 'yes')
            if not include_raw and 'raw_landmarks' in metrics:
                # Remove dados brutos antes de enviar para preservar privacidade por padrão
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

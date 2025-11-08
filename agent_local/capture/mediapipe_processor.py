"""Processador Mediapipe (esqueleto)

Calcula métricas derivadas a partir dos landmarks.
- posture_score: baseado em inclinação média do torso
- gesture_intensity: variação nas posições das mãos
- movement_activity: distância entre centroides entre frames
- facial_expressiveness: variação de landmarks faciais

Nota: Este módulo tenta usar MediaPipe se disponível; para ambientes sem suporte
pode produzir métricas simuladas (útil para desenvolvimento local).
"""
from collections import defaultdict
import math
import numpy as np

try:
    import mediapipe as mp
    MP_AVAILABLE = True
except Exception:
    MP_AVAILABLE = False


class MediapipeProcessor:
    def __init__(self):
        if MP_AVAILABLE:
            self.mp_pose = mp.solutions.pose
            self.mp_hands = mp.solutions.hands
            self.mp_face = mp.solutions.face_mesh
            self.pose = self.mp_pose.Pose(min_detection_confidence=0.3, min_tracking_confidence=0.3)
            self.hands = self.mp_hands.Hands(min_detection_confidence=0.3)
            self.face = self.mp_face.FaceMesh(min_detection_confidence=0.3)

    def _centroid(self, points):
        if not points:
            return None
        pts = np.array(points)
        return pts.mean(axis=0)

    def _distance(self, a, b):
        if a is None or b is None:
            return 0.0
        return float(np.linalg.norm(np.array(a) - np.array(b)))

    def process_frame(self, frame, prev_landmarks):
        """Retorna um dict com métricas e opcionalmente raw_landmarks.
        Prev_landmarks é o último conjunto bruto usado para cálculos de variação.
        """
        # Em MVP, simplificamos: se MediaPipe disponível, extraímos landmarks; senão simulamos.
        raw = {}
        if MP_AVAILABLE:
            # A conversão de cor conforme docs
            import cv2
            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res_pose = self.pose.process(img_rgb)
            res_hands = self.hands.process(img_rgb)
            res_face = self.face.process(img_rgb)

            # Extrair alguns pontos de exemplo
            pose_pts = []
            if res_pose.pose_landmarks:
                for lm in res_pose.pose_landmarks.landmark:
                    pose_pts.append((lm.x, lm.y, lm.z))

            hand_pts = []
            if res_hands.multi_hand_landmarks:
                for hand in res_hands.multi_hand_landmarks:
                    for lm in hand.landmark:
                        hand_pts.append((lm.x, lm.y, lm.z))

            face_pts = []
            if res_face.multi_face_landmarks:
                for face in res_face.multi_face_landmarks:
                    for lm in face.landmark:
                        face_pts.append((lm.x, lm.y, lm.z))

            raw = {'pose': pose_pts, 'hands': hand_pts, 'face': face_pts}
        else:
            # Simulação simples — números determinísticos baseados em frame hash
            # Aqui retornamos valores randômicos pseudo-simples para o MVP
            h, w = frame.shape[:2]
            raw = {'pose': [(0.5, 0.5, 0.0)], 'hands': [(0.6, 0.5, 0.0)], 'face': [(0.48, 0.5, 0.0)]}

        # Calcular métricas a partir de raw
        posture_score = self._compute_posture_score(raw.get('pose', []))
        gesture_intensity = self._compute_gesture_intensity(raw.get('hands', []), prev_landmarks)
        movement_activity = self._compute_movement_activity(raw, prev_landmarks)
        facial_expressiveness = self._compute_facial_expressiveness(raw.get('face', []), prev_landmarks)

        return {
            'posture_score': posture_score,
            'gesture_intensity': gesture_intensity,
            'movement_activity': movement_activity,
            'facial_expressiveness': facial_expressiveness,
            'raw_landmarks': raw
        }

    def _compute_posture_score(self, pose_pts):
        # Exemplo simples: se não há pontos, neutral
        if not pose_pts:
            return 0.5
        # Calcular inclinação entre ombros e quadril (se existirem)
        try:
            # Usar primeiro e último pontos como proxy (MVP simplificado)
            p0 = pose_pts[0]
            pN = pose_pts[-1]
            dy = abs(p0[1] - pN[1])
            score = max(0.0, 1.0 - dy * 2.0)
            return round(score, 3)
        except Exception:
            return 0.5

    def _compute_gesture_intensity(self, hand_pts, prev_landmarks):
        # Intensidade baseada na variação média das posições das mãos
        if not hand_pts:
            return 0.0
        curr_centroid = self._centroid([(x, y) for x, y, z in hand_pts])
        prev = None
        if prev_landmarks and 'hands' in prev_landmarks:
            prev_hand = prev_landmarks['hands']
            prev = self._centroid([(x, y) for x, y, z in prev_hand])
        dist = self._distance(curr_centroid, prev)
        # Normalizar (valor heurístico)
        return round(min(1.0, dist * 10.0), 3)

    def _compute_movement_activity(self, raw, prev_landmarks):
        # Distância entre centroides da pose entre frames
        curr_pose = raw.get('pose', [])
        if not curr_pose:
            return 0.0
        curr_cent = self._centroid([(x, y) for x, y, z in curr_pose])
        prev_cent = None
        if prev_landmarks and 'pose' in prev_landmarks:
            prev_pose = prev_landmarks['pose']
            prev_cent = self._centroid([(x, y) for x, y, z in prev_pose])
        dist = self._distance(curr_cent, prev_cent)
        return round(min(1.0, dist * 10.0), 3)

    def _compute_facial_expressiveness(self, face_pts, prev_landmarks):
        # Variação entre frames de alguns pontos faciais
        if not face_pts:
            return 0.0
        curr_cent = self._centroid([(x, y) for x, y, z in face_pts])
        prev_cent = None
        if prev_landmarks and 'face' in prev_landmarks:
            prev_face = prev_landmarks['face']
            prev_cent = self._centroid([(x, y) for x, y, z in prev_face])
        dist = self._distance(curr_cent, prev_cent)
        return round(min(1.0, dist * 20.0), 3)

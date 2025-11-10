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

        # Heurísticas adicionais de expressão facial (não classificadores):
        # - smile_score: largura relativa da região inferior da face
        # - mouth_open: abertura relativa da boca estimada pela separação vertical
        # - blink: estimativa corta-prazo do fechamento dos olhos (0..1)
        # - brow_raise: elevação relativa da região superior da face
        smile_score = self._estimate_smile(raw.get('face', []))
        mouth_open = self._estimate_mouth_open(raw.get('face', []))
        blink = self._estimate_blink(raw.get('face', []))
        brow_raise = self._estimate_brow_raise(raw.get('face', []))

        return {
            'posture_score': posture_score,
            'gesture_intensity': gesture_intensity,
            'movement_activity': movement_activity,
            'facial_expressiveness': facial_expressiveness,
            'smile_score': smile_score,
            'mouth_open': mouth_open,
            'blink': blink,
            'brow_raise': brow_raise,
            'raw_landmarks': raw
        }

    # --- Heurísticas de expressão facial (valores 0.0..1.0) ---
    def _face_bounds(self, face_pts):
        if not face_pts:
            return None
        xs = [p[0] for p in face_pts]
        ys = [p[1] for p in face_pts]
        return (min(xs), min(ys), max(xs), max(ys))

    def _estimate_smile(self, face_pts):
        b = self._face_bounds(face_pts)
        if not b:
            return 0.0
        x0, y0, x1, y1 = b
        face_w = max(1e-6, x1 - x0)
        # usar pontos da metade inferior da face para estimar largura da boca
        cx = (x0 + x1) / 2.0
        lower = [p for p in face_pts if p[0] >= x0 and p[0] <= x1 and p[1] > (y0 + y1) / 2.0]
        if not lower:
            return 0.0
        xs = [p[0] for p in lower]
        mouth_w = (max(xs) - min(xs))
        score = min(1.0, max(0.0, mouth_w / face_w))
        return round(score, 3)

    def _estimate_mouth_open(self, face_pts):
        b = self._face_bounds(face_pts)
        if not b:
            return 0.0
        x0, y0, x1, y1 = b
        face_h = max(1e-6, y1 - y0)
        cy = (y0 + y1) / 2.0
        upper = [p for p in face_pts if p[1] < cy]
        lower = [p for p in face_pts if p[1] >= cy]
        if not upper or not lower:
            return 0.0
        upper_y = sum(p[1] for p in upper) / len(upper)
        lower_y = sum(p[1] for p in lower) / len(lower)
        open_rel = max(0.0, (lower_y - upper_y) / face_h)
        return round(min(1.0, open_rel * 2.0), 3)

    def _estimate_blink(self, face_pts):
        # Blink heurístico: olhar para variação vertical em regiões laterais superiores (olhos)
        if not face_pts:
            return 0.0
        x0, y0, x1, y1 = self._face_bounds(face_pts)
        if x1 - x0 < 1e-6:
            return 0.0
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        # selecionar pontos na faixa superior lateral (prováveis olhos)
        candidates = [p for p in face_pts if p[1] < cy and (p[0] < cx - (x1-x0)*0.15 or p[0] > cx + (x1-x0)*0.15)]
        if not candidates:
            return 0.0
        ys = [p[1] for p in candidates]
        vert_span = max(ys) - min(ys)
        norm = vert_span / (y1 - y0)
        # baixo span -> olhos fechados -> blink ~1.0; alto span -> olhos abertos -> blink ~0.0
        blink_score = 1.0 - min(1.0, norm * 10.0)
        return round(max(0.0, min(1.0, blink_score)), 3)

    def _estimate_brow_raise(self, face_pts):
        b = self._face_bounds(face_pts)
        if not b:
            return 0.0
        x0, y0, x1, y1 = b
        face_h = max(1e-6, y1 - y0)
        cy = (y0 + y1) / 2.0
        upper = [p for p in face_pts if p[1] < cy]
        if not upper:
            return 0.0
        upper_mean_y = sum(p[1] for p in upper) / len(upper)
        # menor upper_mean_y (mais alto no frame) indica sobrancelha erguida
        rel = max(0.0, (cy - upper_mean_y) / face_h)
        return round(min(1.0, rel * 2.0), 3)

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

    # --- Heurísticas de expressão facial (simples, baseadas em landmarks) ---
    def _face_width_proxy(self, face_pts):
        """Tenta estimar uma largura do rosto a partir dos cantos da boca (índices comuns do FaceMesh).
        Se os índices não existirem, usa bounding box.
        """
        try:
            # Índices mediapipe tipicamente usados: 61 (corner left), 291 (corner right)
            left = face_pts[61]
            right = face_pts[291]
            return float(abs(right[0] - left[0]))
        except Exception:
            xs = [p[0] for p in face_pts]
            if not xs:
                return 1.0
            return float(max(xs) - min(xs))

    def _mouth_open_score(self, face_pts):
        """Calcula abertura da boca como distância entre lábio superior e inferior,
        normalizada pela largura do rosto (valor entre 0 e ~1).
        Usa índices mediapipe: 13 (upper lip), 14 (lower lip) como proxy.
        """
        try:
            up = face_pts[13]
            lo = face_pts[14]
            mouth_h = abs(up[1] - lo[1])
            fw = self._face_width_proxy(face_pts) or 1.0
            return round(min(1.0, mouth_h / fw * 2.0), 3)
        except Exception:
            return 0.0

    def _eye_aspect_ratio(self, eye_pts):
        """EAR simplificado: (vertical distance) / (horizontal distance).
        Expects eye_pts as list of tuples containing [top, bottom, left, right] approximations.
        """
        try:
            top = eye_pts[0]
            bottom = eye_pts[1]
            left = eye_pts[2]
            right = eye_pts[3]
            vert = abs(top[1] - bottom[1])
            hor = abs(left[0] - right[0]) or 1e-6
            return float(vert / hor)
        except Exception:
            return 0.0

    def _compute_blink(self, face_pts):
        """Detecta piscada baseada em EAR abaixo de threshold;
        retorna 1.0 se piscada detectada, 0.0 caso contrário.
        Usa índices aproximados do FaceMesh para olhos.
        """
        try:
            # left eye approximation: top=159, bottom=145, left=33, right=133
            left_eye = [face_pts[159], face_pts[145], face_pts[33], face_pts[133]]
            right_eye = [face_pts[386], face_pts[374], face_pts[263], face_pts[362]]
            ear_l = self._eye_aspect_ratio(left_eye)
            ear_r = self._eye_aspect_ratio(right_eye)
            ear = (ear_l + ear_r) / 2.0
            # threshold heurístico
            return 1.0 if ear > 0 and ear < 0.18 else 0.0
        except Exception:
            return 0.0

    def _compute_smile_score(self, face_pts):
        """Estimativa de sorriso baseada na distância entre cantos da boca normalizada.
        Return 0..1 (maior = mais provável sorriso).
        """
        try:
            left = face_pts[61]
            right = face_pts[291]
            mouth_w = abs(right[0] - left[0])
            fw = self._face_width_proxy(face_pts) or 1.0
            score = mouth_w / fw
            # mapear para 0..1 de forma suave
            return round(min(1.0, max(0.0, (score - 0.25) * 2.0)), 3)
        except Exception:
            return 0.0

    def _compute_brow_raise(self, face_pts):
        """Heurística simples: distância vertical entre sobrancelha e olho, normalizada.
        Retorna tupla (left, right) com valores 0..1.
        """
        try:
            # proxies de índices (podem variar conforme versão MediaPipe)
            left_brow = face_pts[105]
            left_eye_top = face_pts[159]
            right_brow = face_pts[334]
            right_eye_top = face_pts[386]
            fw = self._face_width_proxy(face_pts) or 1.0
            left_val = max(0.0, (left_eye_top[1] - left_brow[1]) / fw)
            right_val = max(0.0, (right_eye_top[1] - right_brow[1]) / fw)
            return (round(min(1.0, left_val * 5.0), 3), round(min(1.0, right_val * 5.0), 3))
        except Exception:
            return (0.0, 0.0)

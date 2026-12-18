"""
Module theo doi ban tay (MediaPipe Hand Landmarker) + chuan hoa + loc nhieu One Euro.
Dung chung cho ca thu du lieu, huan luyen AI va game.
"""
import math
import os
import time

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

HAND_CONN = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]
TIPS = [4, 8, 12, 16, 20]

# Bo 9 lop chieu thuc gon cho 1 nguoi lam (du tinh + dong + combo)
ACTIONS = {
    0: "Thu The",
    1: "Truc Quyen Trai",
    2: "Truc Quyen Phai",
    3: "Song Chuong",
    4: "Nhat Duong Chi",
    5: "Kiem Quyet",
    6: "Kim Cang Ho The",
    7: "Phach Chuong",
    8: "Tu Khi",
}


class OneEuroFilter:
    """Loc rung cho toa do landmark ma khong lam tre khi chuyen dong nhanh."""

    def __init__(self, min_cutoff=1.2, beta=0.04, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.x_prev = None
        self.dx_prev = None
        self.t_prev = None

    @staticmethod
    def _alpha(te, cutoff):
        r = 2 * math.pi * cutoff * te
        return r / (r + 1.0)

    def __call__(self, x, t):
        if self.t_prev is None:
            self.x_prev = x.copy()
            self.dx_prev = np.zeros_like(x)
            self.t_prev = t
            return x
        te = max(t - self.t_prev, 1e-4)
        self.t_prev = t
        a_d = self._alpha(te, self.d_cutoff)
        dx = (x - self.x_prev) / te
        dx_hat = a_d * dx + (1.0 - a_d) * self.dx_prev
        cutoff = self.min_cutoff + self.beta * np.abs(dx_hat)
        a = self._alpha(te, cutoff)
        x_hat = a * x + (1.0 - a) * self.x_prev
        self.x_prev = x_hat
        self.dx_prev = dx_hat
        return x_hat


def normalize_hand(pts_xyz: np.ndarray) -> np.ndarray:
    """
    Chuan hoa 21 diem (21, 3):
      - Goc toa do = co tay (diem 0)
      - Chia cho do dai long ban tay (0 -> 9) de bat bien voi khoang cach camera
    """
    wrist = pts_xyz[0:1, :]
    rel = pts_xyz - wrist
    scale = float(np.linalg.norm(rel[9, :2]))
    if scale < 1e-5:
        scale = 1.0
    return (rel / scale).astype(np.float32)


def extract_frame_features(left_pts: np.ndarray | None, right_pts: np.ndarray | None) -> np.ndarray:
    """
    Tao vector dac trung 1 khung hinh (128 chieu):
      - Tay trai chuan hoa: 21*3 = 63
      - Tay phai chuan hoa: 21*3 = 63
      - Co hien dien 2 tay: 2 (1.0 neu co tay, 0.0 neu khong)
    """
    feat = np.zeros(128, dtype=np.float32)
    if left_pts is not None:
        feat[0:63] = normalize_hand(left_pts).reshape(-1)
        feat[126] = 1.0
    if right_pts is not None:
        feat[63:126] = normalize_hand(right_pts).reshape(-1)
        feat[127] = 1.0
    return feat


class HandTracker:
    def __init__(self, model_path: str, num_hands: int = 2):
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)
        self.filters = {"L": OneEuroFilter(), "R": OneEuroFilter()}
        self.start_t = time.time()
        self._last_ms = -1

    def close(self):
        self.landmarker.close()

    def process(self, bgr_frame):
        """Nhan frame BGR (da lat guong), tra ve dict {'L': (21,3), 'R': (21,3)} (hoac None)."""
        now = time.time()
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        ts = max(self._last_ms + 1, int((now - self.start_t) * 1000))
        self._last_ms = ts
        res = self.landmarker.detect_for_video(mp_img, ts)

        hands = {"L": None, "R": None}
        for i, lm_list in enumerate(res.hand_landmarks):
            # Do anh da lat guong, 'Right' trong MediaPipe tuong ung tay trai nguoi choi
            raw_side = res.handedness[i][0].category_name
            side = "L" if raw_side == "Right" else "R"
            arr = np.array([[lm.x, lm.y, lm.z] for lm in lm_list], dtype=np.float32)
            # If two hands happen to share predicted handedness, disambiguate by screen X
            if hands[side] is not None:
                other = "R" if side == "L" else "L"
                if float(arr[0, 0]) < float(hands[side][0, 0]):
                    hands["R"] = hands[side]
                    side = "L"
                else:
                    side = other
            hands[side] = self.filters[side](arr, now)
        return hands


def draw_hands(frame, hands):
    h, w = frame.shape[:2]
    for side, pts in hands.items():
        if pts is None:
            continue
        col = (255, 200, 60) if side == "L" else (60, 165, 255)
        px = [(int(p[0] * w), int(p[1] * h)) for p in pts]
        for a, b in HAND_CONN:
            cv2.line(frame, px[a], px[b], col, 2)
        for i, p in enumerate(px):
            cv2.circle(frame, p, 5 if i in TIPS else 3, (255, 255, 255), -1)

"""
Bo phan loai cu chi & hanh dong tay (ban DE CHOI - nhay va de nhan dien).
Quy tac dem ngon don gian:
  - 0 ngon (Nam dam) + vung nhe : Truc Quyen
  - 1 ngon tro                   : Nhat Duong Chi
  - 2 ngon (tro + giua)          : Kiem Quyet
  - 3 ngon (hoac chum cai + tro) : Tu Khi
  - 4-5 ngon giu yen             : Kim Cang Ho The (Do don)
  - 4-5 ngon + vung nhe          : Song Chuong
"""
import math

import numpy as np

TIPS = [4, 8, 12, 16, 20]
PIPS = [3, 6, 10, 14, 18]


def _dist2d(a, b):
    return math.hypot(float(a[0] - b[0]), float(a[1] - b[1]))


def fingers_up(pts: np.ndarray) -> list[bool]:
    wrist = pts[0]
    res = [_dist2d(pts[4], pts[17]) > _dist2d(pts[3], pts[17]) * 1.05]
    for tip, pip in zip(TIPS[1:], PIPS[1:]):
        res.append(_dist2d(pts[tip], wrist) > _dist2d(pts[pip], wrist) * 1.05)
    return res


def is_pinch(pts: np.ndarray) -> bool:
    hand_size = max(_dist2d(pts[0], pts[9]), 1e-5)
    return _dist2d(pts[4], pts[8]) < hand_size * 0.48


def gesture_quality(pts: np.ndarray, action: str, speed: float) -> int:
    up = fingers_up(pts)
    if action == "Nhat Duong Chi":
        ratio = _dist2d(pts[8], pts[0]) / max(_dist2d(pts[6], pts[0]), 1e-5)
        return int(min(100, max(65, 65 + (ratio - 1.05) * 40)))
    if action == "Kiem Quyet":
        return 88 if up[1] and up[2] else 75
    if action in ("Truc Quyen", "Song Chuong"):
        return int(min(100, max(75, 70 + speed * 800)))
    if action == "Tu Khi":
        return 90
    if action == "Kim Cang Ho The":
        return int(min(100, 70 + sum(up) * 6))
    return 80


class RuleGestureClassifier:
    def __init__(self):
        self.prev_pt = {"L": None, "R": None}

    def predict(self, hands: dict):
        by_side = {}
        max_fingers = 0
        for side in ("L", "R"):
            pts = hands.get(side)
            if pts is None:
                self.prev_pt[side] = None
                continue
            # Dung trung binh co tay (0) va goc ngon giua (9) de bat van toc nhay hon
            center = (pts[0] + pts[9]) * 0.5
            prev = self.prev_pt[side]
            speed = _dist2d(center, prev) if prev is not None else 0.0
            self.prev_pt[side] = center.copy()

            up = fingers_up(pts)
            cnt_4 = sum(up[1:])  # dem 4 ngon chinh (bo ngon cai cho on dinh)
            cnt = sum(up)
            max_fingers = max(max_fingers, cnt)

            if cnt_4 == 1 and up[1]:
                act = "Nhat Duong Chi"
            elif cnt_4 == 2 and up[1] and up[2]:
                act = "Kiem Quyet"
            elif cnt_4 == 3 or is_pinch(pts):
                act = "Tu Khi"
            elif cnt_4 == 0:
                act = "Truc Quyen" if speed > 0.012 else "Thu The"
            elif cnt_4 >= 4:
                act = "Song Chuong" if speed > 0.017 else "Kim Cang Ho The"
            else:
                act = "Thu The"

            by_side[side] = {"action": act, "fingers": cnt, "quality": gesture_quality(pts, act, speed), "speed": speed}

        if not by_side:
            return {"action": "Thu The", "fingers": 0, "quality": 0, "side": None, "by_side": {}}

        priority = ["Song Chuong", "Truc Quyen", "Kiem Quyet", "Nhat Duong Chi", "Tu Khi", "Kim Cang Ho The", "Thu The"]
        best_side = min(by_side.keys(), key=lambda s: priority.index(by_side[s]["action"]))
        best = by_side[best_side]
        return {
            "action": best["action"],
            "fingers": max_fingers,
            "quality": best["quality"],
            "side": best_side,
            "by_side": by_side,
        }

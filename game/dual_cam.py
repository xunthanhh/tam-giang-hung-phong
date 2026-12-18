"""Unified webcam pipeline supporting 1-hand classic, 2-hand simultaneous, and 2-player split-cam."""

import math
from pathlib import Path
import threading
import time

import cv2
import pygame

from game.campaign import Input
from perception.gesture_classifier import RuleGestureClassifier, fingers_up
from perception.hand_tracker import HandTracker, draw_hands

ROOT = Path(__file__).resolve().parents[1]
GESTURES = {
    "Nhat Duong Chi": "point",
    "Kiem Quyet": "light",
    "Tu Khi": "heavy",
    "Kim Cang Ho The": "palm",
    "Song Chuong": "swipe",
    "Nam Dam": "fist",
}
NAMES = {
    "rest": "Thả tay",
    "point": "1 ngón",
    "light": "2 ngón",
    "heavy": "3 ngón",
    "palm": "Xòe tay",
    "swipe": "Vung tay",
    "fist": "Nắm tay",
}


class HandState:
    """Debounced single-hand pose & center-lane tracker (used per player in split mode and per hand in 2-hand mode)."""

    def __init__(self, center_range=(0.39, 0.61)):
        self.candidate = self.pose = "rest"
        self.held = self.center_held = 0.0
        self.lane = 0
        self.hand_x = None
        self.tracking = False
        self.confirmed_pose = None
        self.dodge_wait = 0.0
        self.release_required = False
        self.center_min, self.center_max = center_range

    def observe(self, raw, hand_x, dt):
        self.tracking = hand_x is not None
        candidate = GESTURES.get(raw, "rest") if self.tracking else "rest"
        if candidate != self.candidate:
            self.candidate, self.held = candidate, 0.0
        else:
            self.held += dt
        if self.held >= 0.07 or candidate == "swipe" or not self.tracking:
            if self.pose != candidate:
                self.center_held = 0.0
            self.pose = candidate
        if self.confirmed_pose != candidate and self.held >= 0.13:
            self.confirmed_pose = None
        if candidate == "rest" and self.held >= 0.13:
            self.release_required = False
        self.dodge_wait = max(0.0, self.dodge_wait - dt)

        left = self.center_min + (0.03 if self.lane == -1 else 0.0)
        right = self.center_max - (0.03 if self.lane == 1 else 0.0)
        if hand_x is None:
            self.hand_x = None
        elif self.hand_x is None:
            self.hand_x = hand_x
        else:
            self.hand_x += (hand_x - self.hand_x) * (1.0 - math.exp(-dt / 0.044))

        lane = 0 if self.hand_x is None else -1 if self.hand_x < left else 1 if self.hand_x > right else 0
        self.lane = lane
        if lane or self.pose != self.candidate:
            self.center_held = 0.0
        else:
            self.center_held += dt

    @property
    def status(self):
        if self.release_required and self.tracking:
            return "Thả tay để tiếp tục"
        return NAMES[self.pose] if self.tracking else "Chờ tay"

    def confirm(self, allowed=("point",), limit=0.62):
        if (
            self.tracking
            and self.confirmed_pose is None
            and not self.release_required
            and self.center_held >= limit
            and self.pose in allowed
        ):
            self.confirmed_pose = self.pose
            return self.pose
        return None

    def confirmation(self, game, menu=False, has_checkpoint=False):
        if not self.tracking or self.confirmed_pose is not None or self.release_required or getattr(game, "travel", None):
            return 0.0
        if menu:
            return min(1.0, self.center_held / 0.72) if self.pose in ("point", "light", "heavy") else 0.0
        if game.mode in ("mission_reward", "choice", "market_choice"):
            if game.mode == "mission_reward" and game.reward_elapsed < 2.5:
                return 0.0
            return min(1.0, self.center_held / 0.84) if self.pose in ("point", "light") else 0.0
        if getattr(game, "mode", "play") == "prepare":
            return min(1.0, self.center_held / 0.78) if self.pose in ("point", "light", "heavy", "palm") else 0.0
        if self.pose == "fist" and getattr(game, "can_switch_style", False):
            return min(1.0, self.center_held / 0.90)
        if self.pose != "point":
            return 0.0
        if getattr(game, "dialogue", -1) >= 0:
            return min(1.0, self.center_held / 0.42) if getattr(game, "dialogue_ready", False) else 0.0
        return min(1.0, self.center_held / 0.49) if getattr(game, "point_prompt", "") else 0.0

    def command(self, game):
        if getattr(game, "travel", None) is not None:
            self.release_required = True
            return Input()
        if self.release_required:
            if self.candidate == "rest" and self.held >= 0.13:
                self.release_required = False
            return Input()
        if not self.tracking:
            return Input()
        if game.mode == "mission_reward":
            if game.reward_elapsed < 2.5:
                return Input()
            pick = self.confirm(("point", "light"), 0.84)
            return Input(interact=pick == "point", choice=2 if pick == "light" else 0)
        if game.mode in ("choice", "market_choice"):
            pose = self.confirm(("point", "light"), 0.84)
            return Input(choice=1 if pose == "point" else 2 if pose == "light" else 0)
        if game.dialogue >= 0:
            return Input(interact=game.dialogue_ready and self.confirm(("point",), 0.42) is not None)
        if self.pose == "fist":
            switch = game.can_switch_style and self.confirm(("fist",), 0.90) is not None
            return Input(switch_style=switch)
        if self.pose == "point":
            if game.practicing and not self.lane:
                return Input(skip_practice=self.confirm(("point",), 1.9) is not None)
            if not self.lane and game.point_prompt:
                return Input(interact=self.confirm(("point",), 0.49) is not None)
            return Input(move=self.lane)
        nearest = min(game.living, key=lambda enemy: abs(enemy.x - game.x), default=None)
        face = 0
        if nearest and abs(nearest.x - game.x) < 161:
            face = 1 if nearest.x > game.x else -1
        if self.pose == "swipe" and not self.dodge_wait:
            self.dodge_wait = 0.79
            return Input(move=self.lane or -(face or game.facing), dodge=True, face=face)
        stable = self.pose == self.candidate
        return Input(light=stable and self.pose == "light", heavy=stable and self.pose == "heavy",
                     guard=self.pose == "palm", face=face)


def _classify_single_hand(clf, hand_pts):
    """Run existing RuleGestureClassifier + held-fist safety on a single landmark array."""
    if hand_pts is None:
        return "Thu The", None
    pred = clf.predict({"L": None, "R": hand_pts})
    action = pred["action"]
    closed_fist = not any(fingers_up(hand_pts)[1:])
    if closed_fist:
        tip = math.dist(hand_pts[0, :2], hand_pts[8, :2])
        knuckle = math.dist(hand_pts[0, :2], hand_pts[5, :2])
        if action in ("Thu The", "Truc Quyen") or tip < 0.89 * knuckle:
            action = "Nam Dam"
    lm = 8 if action == "Nhat Duong Chi" else 9
    return action, float(hand_pts[lm, 0])


class DualCamPipeline:
    """Thread-safe webcam pipeline supporting '1hand', '2hand', and 'split' (P1 | P2) modes."""

    def __init__(self, mode="2hand"):
        self.mode = mode  # '1hand', '2hand', 'split'
        self.cap = self._open_camera()
        if self.cap is None:
            raise OSError("Không tìm thấy webcam")

        self._model_path = str(ROOT / "models" / "hand_landmarker.task")
        self._tracker_2h = None
        self._tracker_p1 = HandTracker(self._model_path, num_hands=1)
        self._tracker_p2 = None
        self._clf_main = RuleGestureClassifier()
        self._clf_l = RuleGestureClassifier()
        self._clf_r = RuleGestureClassifier()

        self.left = HandState((0.18, 0.34))   # left half center ~0.26 in 2hand
        self.right = HandState((0.66, 0.82))  # right half center ~0.74 in 2hand
        self.p1 = HandState((0.36, 0.64))     # cropped left frame (0..1)
        self.p2 = HandState((0.36, 0.64))     # cropped right frame (0..1)
        self.single = HandState((0.39, 0.61))

        self.frame = None
        self.failures = 0
        self._stop = threading.Event()
        self._sample = None
        self._last_img = None
        self._lock = threading.Lock()
        self._reader = threading.Thread(target=self._capture, daemon=True)
        self._reader.start()

    @staticmethod
    def _open_camera():
        for args in ((0,), (0, cv2.CAP_DSHOW), (1,)):
            cap = cv2.VideoCapture(*args)
            if cap.isOpened():
                try:
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass
                return cap
            cap.release()
        return None

    @property
    def gestures(self):
        return self.single

    def set_mode(self, mode):
        if mode in ("1hand", "2hand", "split"):
            self.mode = mode

    def close(self):
        self._stop.set()
        self._reader.join(timeout=1.2)

    def _capture(self):
        failures = 0
        try:
            while not self._stop.is_set():
                ok, image = self.cap.read()
                if not ok:
                    failures += 1
                    with self._lock:
                        self._sample = (time.monotonic(), failures, "1hand", {}, None)
                    self._stop.wait(0.045)
                    continue

                failures = 0
                cur_mode = self.mode
                # Mirror image at crisp 640x360 so split crops stay 320x360
                image = cv2.flip(cv2.resize(image, (640, 360)), 1)
                data = {}

                if cur_mode == "split":
                    if self._tracker_p2 is None:
                        self._tracker_p2 = HandTracker(self._model_path, num_hands=1)
                    left_crop = image[:, :320].copy()
                    right_crop = image[:, 320:].copy()
                    h1 = self._tracker_p1.process(left_crop)
                    h2 = self._tracker_p2.process(right_crop)
                    p1_pts = h1.get("R") if h1.get("R") is not None else h1.get("L")
                    p2_pts = h2.get("R") if h2.get("R") is not None else h2.get("L")
                    a1, x1 = _classify_single_hand(self._clf_l, p1_pts)
                    a2, x2 = _classify_single_hand(self._clf_r, p2_pts)
                    data = {"p1": (a1, x1), "p2": (a2, x2)}
                    draw_hands(left_crop, {"L": p1_pts})
                    draw_hands(right_crop, {"R": p2_pts})
                    image[:, :320] = left_crop
                    image[:, 320:] = right_crop
                    # Crisp center split guide & team labels
                    cv2.line(image, (320, 0), (320, 360), (140, 210, 250), 2)
                    cv2.rectangle(image, (8, 6), (116, 30), (14, 24, 38), -1)
                    cv2.putText(image, "P1 (TRAI)", (14, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (140, 224, 255), 2)
                    cv2.rectangle(image, (520, 6), (632, 30), (38, 16, 18), -1)
                    cv2.putText(image, "P2 (PHAI)", (528, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (130, 165, 255), 2)
                elif cur_mode == "2hand":
                    if self._tracker_2h is None:
                        self._tracker_2h = HandTracker(self._model_path, num_hands=2)
                    hands = self._tracker_2h.process(image)
                    # Disambiguate purely if one side is empty but hand sits on opposite side
                    l_pts, r_pts = hands.get("L"), hands.get("R")
                    al, xl = _classify_single_hand(self._clf_l, l_pts)
                    ar, xr = _classify_single_hand(self._clf_r, r_pts)
                    data = {"L": (al, xl), "R": (ar, xr)}
                    draw_hands(image, hands)
                    cv2.line(image, (320, 12), (320, 348), (110, 126, 146), 1)
                    cv2.putText(image, "TAY TRAI: DI CHUYEN", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (130, 220, 255), 1)
                    cv2.putText(image, "TAY PHAI: CHIEU THUC", (450, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 210, 110), 1)
                else:
                    hands = self._tracker_p1.process(image)
                    pts = hands.get("R") if hands.get("R") is not None else hands.get("L")
                    act, hx = _classify_single_hand(self._clf_main, pts)
                    data = {"S": (act, hx)}
                    draw_hands(image, {"R": pts})

                rgb = cv2.cvtColor(cv2.resize(image, (320, 180)), cv2.COLOR_BGR2RGB)
                with self._lock:
                    self._sample = (time.monotonic(), 0, cur_mode, data, rgb)
        except (cv2.error, RuntimeError, ValueError, OSError):
            with self._lock:
                self._sample = (time.monotonic(), 30, self.mode, {}, None)
        finally:
            for tr in (self._tracker_2h, self._tracker_p1, self._tracker_p2):
                if tr is not None:
                    try:
                        tr.close()
                    except Exception:
                        pass
            self.cap.release()

    def read(self, dt):
        with self._lock:
            sample = self._sample
        if sample is None:
            return
        captured, failures, cur_mode, data, rgb = sample
        if time.monotonic() - captured > 1.50:
            failures = max(30, failures)
        self.failures = failures
        if failures or cur_mode != self.mode:
            for st in (self.left, self.right, self.p1, self.p2, self.single):
                st.observe("Thu The", None, dt)
            return
        if rgb is not None and rgb is not self._last_img:
            self._last_img = rgb
            self.frame = pygame.image.frombuffer(rgb, (320, 180), "RGB").copy()

        if cur_mode == "split":
            a1, x1 = data.get("p1", ("Thu The", None))
            a2, x2 = data.get("p2", ("Thu The", None))
            self.p1.observe(a1, x1, dt)
            self.p2.observe(a2, x2, dt)
            action, x = (a1, x1) if x1 is not None else (a2, x2)
            self.single.observe(action, x, dt)
        elif cur_mode == "2hand":
            al, xl = data.get("L", ("Thu The", None))
            ar, xr = data.get("R", ("Thu The", None))
            self.left.observe(al, xl, dt)
            self.right.observe(ar, xr, dt)
            # Keep single mirrored to active hand so 1-hand menu prompts still work seamlessly
            if xr is not None:
                self.single.observe(ar, xr, dt)
            elif xl is not None:
                self.single.observe(al, xl, dt)
            else:
                self.single.observe("Thu The", None, dt)
        else:
            act, hx = data.get("S", ("Thu The", None))
            self.single.observe(act, hx, dt)

    def command_two_hands(self, game):
        """Translate Left hand (move/block/dodge) + Right hand (attack/combo/switch), with seamless 1-hand fallback."""
        l, r = self.left, self.right
        if game.travel is not None:
            l.release_required = r.release_required = True
            self.single.release_required = True
            return Input()
        if game.mode in ("mission_reward", "choice", "market_choice"):
            return self.single.command(game)

        # If only one hand is raised in frame, behave cleanly as single-hand control
        # so 1-finger movement/dialogue/practice works anywhere across the full frame!
        if not (l.tracking and r.tracking):
            return self.single.command(game)

        for h in (l, r):
            if h.release_required:
                if h.candidate == "rest" and h.held >= 0.13:
                    h.release_required = False
        if r.release_required:
            return Input()

        nearest = min(game.living, key=lambda enemy: abs(enemy.x - game.x), default=None)
        face = 0
        if game.practicing and r.pose in ("light", "heavy"):
            face = 1 if 327 >= game.x else -1
        elif nearest and abs(nearest.x - game.x) < 175:
            face = 1 if nearest.x > game.x else -1

        # Left hand: smooth movement + Palm Block + Swipe Dodge
        move = l.lane
        guard = l.pose == "palm"
        dodge = False
        if l.pose == "swipe" and not l.dodge_wait:
            l.dodge_wait = 0.72
            dodge = True
            move = l.lane or -(face or game.facing)

        # Right hand: attack (2/3 fingers) & stance switch (fist) simultaneously while moving!
        # 1 finger ('point') is reserved for walk/interact/skip_practice and NEVER attacks.
        switch_style = False
        light = heavy = interact = skip_practice = False
        if not r.release_required:
            if r.pose == "fist":
                switch_style = game.can_switch_style and r.confirm(("fist",), 0.72) is not None
            elif r.pose == "point":
                if game.practicing and not r.lane:
                    skip_practice = r.confirm(("point",), 1.6) is not None
                elif game.dialogue >= 0:
                    interact = game.dialogue_ready and r.confirm(("point",), 0.42) is not None
                elif game.point_prompt:
                    interact = r.confirm(("point",), 0.49) is not None
            elif r.pose == "light":
                light = r.pose == r.candidate
            elif r.pose == "heavy":
                heavy = r.pose == r.candidate
            elif r.pose == "palm":
                guard = True
            elif r.pose == "swipe" and not r.dodge_wait:
                r.dodge_wait = 0.72
                dodge = True
        return Input(
            move=move,
            light=light,
            heavy=heavy,
            guard=guard,
            dodge=dodge,
            interact=interact,
            face=face,
            skip_practice=skip_practice,
            switch_style=switch_style,
        )

    @staticmethod
    def state_to_versus_input(st: HandState) -> Input:
        if not st.tracking:
            return Input()
        if st.release_required:
            if st.candidate == "rest" and st.held >= 0.13:
                st.release_required = False
            return Input()
        if st.pose == "point":
            return Input(move=st.lane)
        if st.pose == "fist":
            return Input(switch_style=st.confirm(("fist",), 0.75) is not None)
        if st.pose == "swipe" and not st.dodge_wait:
            st.dodge_wait = 0.72
            return Input(move=st.lane, dodge=True)
        stable = st.pose == st.candidate
        return Input(
            move=st.lane if st.lane else 0,
            light=stable and st.pose == "light",
            heavy=stable and st.pose == "heavy",
            guard=st.pose == "palm",
        )

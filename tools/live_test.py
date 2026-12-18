"""
Test REALTIME mo hinh AI (LSTM) qua webcam, dat canh bo luat (Rule-based) de so sanh.

Chay:  python tools/live_test.py      (can train truoc: train.bat)
Phim:  q / ESC thoat
"""
import os
import sys
import time

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from perception.ai_classifier import LSTMActionClassifier
from perception.gesture_classifier import RuleGestureClassifier
from perception.hand_tracker import HandTracker, draw_hands

MODEL_PATH = os.path.join(ROOT, "models", "hand_landmarker.task")
LSTM_PATH = os.path.join(ROOT, "models", "lstm_actions.pt")


def put(frame, text, org, scale=0.55, col=(230, 230, 230), th=1):
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), th + 2, cv2.LINE_AA)
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, th, cv2.LINE_AA)


def main():
    if not os.path.exists(LSTM_PATH):
        print("Chua co models/lstm_actions.pt -> hay chay train.bat truoc!")
        return
    ai = LSTMActionClassifier(LSTM_PATH)
    if "synthetic" in str(ai.cfg.get("data", "")).lower():
        print("[!] CANH BAO: model dang duoc train tu DU LIEU GIA LAP -> nhan dien that se kem. Hay thu du lieu that.")
    rule = RuleGestureClassifier()
    tracker = HandTracker(MODEL_PATH)
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Khong mo duoc webcam!")
        return
    fired_text, fired_t = "", 0.0
    t_prev, fps = time.time(), 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)
            hands = tracker.process(frame)
            draw_hands(frame, hands)
            res = ai.push(hands)
            rres = rule.predict(hands)
            now = time.time()
            fps = 0.9 * fps + 0.1 / max(now - t_prev, 1e-3)
            t_prev = now
            if res["fired"]:
                fired_text, fired_t = f"{res['action']} ({res['conf'] * 100:.0f}%)", now

            h, w = frame.shape[:2]
            panel_w = 300
            cv2.rectangle(frame, (w - panel_w, 0), (w, h), (18, 14, 12), -1)
            put(frame, "LSTM - xac suat", (w - panel_w + 10, 24), 0.6, (74, 215, 255), 2)
            probs = res["probs"]
            for i, name in enumerate(ai.class_names):
                y = 50 + i * 30
                p = float(probs[i]) if len(probs) else 0.0
                col = (0, 220, 120) if i == int(np.argmax(probs)) else (120, 120, 120)
                cv2.rectangle(frame, (w - panel_w + 10, y - 14), (w - panel_w + 10 + int(150 * p), y + 4), col, -1)
                put(frame, f"{name} {p * 100:4.0f}%", (w - panel_w + 12, y), 0.45)
            y0 = 50 + len(ai.class_names) * 30 + 10
            put(frame, f"LSTM chot: {res['action']}", (w - panel_w + 10, y0), 0.55, (0, 255, 255), 2)
            put(frame, f"Rule: {rres['action']}", (w - panel_w + 10, y0 + 28), 0.55, (255, 200, 120))
            put(frame, f"FPS {fps:4.1f} | AI {res['latency_ms']:.1f} ms", (w - panel_w + 10, y0 + 56), 0.5)
            if fired_text and now - fired_t < 1.0:
                put(frame, fired_text, (30, h - 40), 1.3, (0, 255, 255), 3)
            cv2.imshow("Live test AI - Vo Lam Truyen Ky", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

"""
Cong cu thu du lieu 9 chieu tay (ban 2 - luu toa do GOC de AI hoc ca chuyen dong).

Chay:
  python tools/record_dataset.py --nguoi Minh
  (bo trong --nguoi thi chuong trinh se hoi ten nguoi quay)

Phim:
  0..8      : chon chieu can thu
  SPACE     : dem nguoc 1.5s roi ghi 30 khung (~1 giay) = 1 mau
  A         : BAT/TAT che do tu dong (ghi lien tuc, nghi 1.2s giua cac lan)
  BACKSPACE : xoa mau vua ghi (neu lam sai)
  q / ESC   : thoat

Moi mau luu thanh file .npz trong data/<id_chieu>/<nguoi>_<thoi_gian>.npz gom:
  raw   : (30, 2, 21, 3) toa do anh goc (0..1) cua tay Trai/Phai (0 neu khong thay tay)
  mask  : (30, 2)        1 neu thay tay o khung do
  t     : (30,)          thoi diem tung khung (giay, tinh tu khung dau)
  label, subject
Mau bi THIEU tay qua nhieu (>35% khung) se tu dong bi loai de du lieu sach.
"""
import argparse
import os
import re
import sys
import time

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from perception.action_set import CLASS_NAMES, INSTRUCTIONS, NUM_CLASSES
from perception.hand_tracker import HandTracker, draw_hands

MODEL_PATH = os.path.join(ROOT, "models", "hand_landmarker.task")
DATA_DIR = os.path.join(ROOT, "data")
SEQ_LEN = 30
COUNTDOWN_S = 1.5
AUTO_REST_S = 1.2
TARGET_PER_CLASS = 25
MAX_MISSING_RATIO = 0.35

def safe_name(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "", s.strip())
    return s or "NguoiChoi"


def count_samples(subject: str):
    total, mine = {}, {}
    for cid in range(NUM_CLASSES):
        cdir = os.path.join(DATA_DIR, str(cid))
        os.makedirs(cdir, exist_ok=True)
        files = [f for f in os.listdir(cdir) if f.endswith((".npz", ".npy"))]
        total[cid] = len(files)
        mine[cid] = len([f for f in files if f.startswith(subject + "_")])
    return total, mine


def check_quality(mask: np.ndarray, cls: int) -> tuple[bool, str]:
    any_hand = mask.max(axis=1)
    if 1.0 - any_hand.mean() > MAX_MISSING_RATIO:
        return False, "Mat tay qua nhieu - lam lai!"
    return True, "Da luu!"


def put(frame, text, org, scale=0.5, col=(230, 230, 230), th=1):
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), th + 2, cv2.LINE_AA)
    cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, th, cv2.LINE_AA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nguoi", default=None, help="Ten nguoi quay (khong dau), vd: Minh")
    ap.add_argument("--cam", type=int, default=0)
    args = ap.parse_args()

    subject = args.nguoi or input("Nhap ten nguoi quay (khong dau, vd Minh): ")
    subject = safe_name(subject)
    print(f"[i] Nguoi quay: {subject}. Du lieu luu vao: {DATA_DIR}")

    if not os.path.exists(MODEL_PATH):
        print(f"Khong tim thay model tai {MODEL_PATH}")
        return
    cap = cv2.VideoCapture(args.cam)
    if not cap.isOpened():
        print("Khong mo duoc webcam!")
        return

    tracker = HandTracker(MODEL_PATH)
    cur_cls = 0
    state = "IDLE"  # IDLE | COUNTDOWN | RECORDING | REST
    state_t = 0.0
    auto = False
    buf_raw, buf_mask, buf_t = [], [], []
    total, mine = count_samples(subject)
    last_saved = None
    msg, msg_t, msg_col = "", 0.0, (0, 255, 0)

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)
            hands = tracker.process(frame)
            draw_hands(frame, hands)
            now = time.time()
            h, w = frame.shape[:2]

            if state == "COUNTDOWN":
                rem = COUNTDOWN_S - (now - state_t)
                if rem <= 0:
                    state, buf_raw, buf_mask, buf_t = "RECORDING", [], [], []
                else:
                    put(frame, f"Chuan bi: {rem:.1f}s", (w // 2 - 140, h // 2), 1.3, (0, 220, 255), 3)
            elif state == "REST":
                rem = AUTO_REST_S - (now - state_t)
                put(frame, f"Nghi... {rem:.1f}s (A de dung)", (w // 2 - 180, h // 2), 1.0, (0, 220, 255), 2)
                if rem <= 0:
                    state, buf_raw, buf_mask, buf_t = "RECORDING", [], [], []
            elif state == "RECORDING":
                raw = np.zeros((2, 21, 3), np.float32)
                m = np.zeros(2, np.float32)
                for i, side in enumerate(("L", "R")):
                    if hands[side] is not None:
                        raw[i] = hands[side]
                        m[i] = 1.0
                buf_raw.append(raw)
                buf_mask.append(m)
                buf_t.append(now)
                cv2.rectangle(frame, (8, 8), (w - 8, h - 8), (0, 0, 255), 4)
                put(frame, f"DANG GHI... {len(buf_raw)}/{SEQ_LEN}", (w // 2 - 150, 46), 1.0, (0, 0, 255), 3)
                if len(buf_raw) >= SEQ_LEN:
                    raw_a = np.stack(buf_raw)
                    mask_a = np.stack(buf_mask)
                    t_a = np.array(buf_t) - buf_t[0]
                    good, msg = check_quality(mask_a, cur_cls)
                    msg_t = now
                    if good:
                        fname = f"{subject}_{int(now * 1000)}.npz"
                        path = os.path.join(DATA_DIR, str(cur_cls), fname)
                        np.savez_compressed(path, raw=raw_a, mask=mask_a, t=t_a.astype(np.float32),
                                            label=cur_cls, subject=subject)
                        last_saved = (path, cur_cls)
                        total[cur_cls] += 1
                        mine[cur_cls] += 1
                        msg_col = (0, 255, 0)
                        fps = (SEQ_LEN - 1) / max(t_a[-1], 1e-3)
                        msg = f"Da luu! ({fps:.0f} fps)"
                    else:
                        msg_col = (0, 80, 255)
                    if auto and mine[cur_cls] < TARGET_PER_CLASS:
                        state, state_t = "REST", now
                    else:
                        if auto and mine[cur_cls] >= TARGET_PER_CLASS:
                            msg, msg_col = f"Du {TARGET_PER_CLASS} mau! Chon chieu khac", (0, 255, 255)
                        auto = False
                        state = "IDLE"

            # --- Bang trang thai ---
            cv2.rectangle(frame, (10, 10), (330, 70 + NUM_CLASSES * 26), (18, 14, 12), -1)
            put(frame, f"Nguoi: {subject} | muc tieu {TARGET_PER_CLASS}/chieu", (18, 32), 0.48, (74, 215, 255))
            put(frame, "0-8 chon | SPACE ghi | A tu dong | BKSP xoa", (18, 52), 0.42, (180, 180, 180))
            for cid in range(NUM_CLASSES):
                y = 78 + cid * 26
                sel = cid == cur_cls
                done = mine[cid] >= TARGET_PER_CLASS
                col = (0, 240, 255) if sel else ((120, 230, 120) if done else (200, 195, 185))
                put(frame, f"[{cid}] {CLASS_NAMES[cid]}: {mine[cid]} (tong {total[cid]})", (18, y), 0.48, col,
                    2 if sel else 1)

            # Huong dan chieu dang chon + che do
            cv2.rectangle(frame, (0, h - 58), (w, h), (18, 14, 12), -1)
            put(frame, INSTRUCTIONS[cur_cls], (12, h - 34), 0.52, (255, 255, 255))
            put(frame, "TU DONG: BAT" if auto else "TU DONG: TAT", (12, h - 10), 0.5,
                (0, 255, 0) if auto else (150, 150, 150))
            if msg and now - msg_t < 1.6:
                put(frame, msg, (w - 340, h - 10), 0.6, msg_col, 2)

            cv2.imshow("Thu du lieu - Vo Lam Truyen Ky", frame)
            k = cv2.waitKey(1) & 0xFF
            if k in (ord("q"), 27):
                break
            if k in (ord("a"), ord("A")):
                auto = not auto
                if auto and state == "IDLE":
                    state, state_t = "COUNTDOWN", now
                elif not auto and state == "REST":
                    state = "IDLE"
            if k == 8 and last_saved and state in ("IDLE", "REST"):  # Backspace
                path, cid = last_saved
                if os.path.exists(path):
                    os.remove(path)
                    total[cid] -= 1
                    mine[cid] -= 1
                    msg, msg_t, msg_col = "Da xoa mau vua ghi", now, (0, 200, 255)
                last_saved = None
            if state == "IDLE":
                if ord("0") <= k <= ord("8"):
                    cur_cls = k - ord("0")
                elif k == ord(" "):
                    state, state_t = "COUNTDOWN", now
    finally:
        tracker.close()
        cap.release()
        cv2.destroyAllWindows()
        print("[i] So mau cua", subject, ":", {CLASS_NAMES[c]: mine[c] for c in range(NUM_CLASSES)})


if __name__ == "__main__":
    main()

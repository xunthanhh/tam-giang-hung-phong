"""
Sinh DU LIEU GIA LAP 9 chieu tay (cung dinh dang .npz voi record_dataset.py).
MUC DICH: kiem tra pipeline train/bao cao chay dung TRUOC khi co du lieu that.
KHONG dung so lieu tu du lieu gia lap cho bao cao!

Chay:
  python tools/make_synthetic_data.py --subjects 3 --per-class 25
  python tools/train_ai.py --data data_synthetic
"""
import argparse
import os
import shutil
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from perception.action_set import NUM_CLASSES

T = 30
# Goc MCP (x, y) trong don vi long ban tay, tay PHAI trong anh guong (ngon cai o ben trai)
MCP = {1: (-0.25, -0.95), 2: (0.0, -1.0), 3: (0.22, -0.93), 4: (0.42, -0.80)}
SEG = {1: (0.45, 0.27, 0.22), 2: (0.50, 0.30, 0.23), 3: (0.46, 0.28, 0.22), 4: (0.36, 0.22, 0.20)}
FAN = {1: -8, 2: 0, 3: 8, 4: 18}
FLEX = (80, 100, 70)  # do gap toi da tai MCP, PIP, DIP

POSES = {  # do gap: [cai, tro, giua, ap ut, ut]
    "fist": [1, 1, 1, 1, 1],
    "open": [0, 0, 0, 0, 0],
    "point": [1, 0, 1, 1, 1],
    "v": [1, 0, 0, 1, 1],
    "three": [1, 0, 0, 0, 1],
    "knife": [0.3, 0, 0, 0, 0],
    "relax": [0.4, 0.35, 0.4, 0.45, 0.5],
}


def hand_template(curl, fan_scale=1.0):
    """Tra ve (21,3) toa do cuc bo cua 1 ban tay phai (co tay o goc, ngon huong len -y)."""
    pts = np.zeros((21, 3), np.float32)
    # Ngon cai: noi suy giua duoi va gap
    ext = np.array([[-0.30, -0.25, 0], [-0.55, -0.45, -0.05], [-0.70, -0.65, -0.08], [-0.82, -0.82, -0.10]])
    fold = np.array([[-0.28, -0.25, 0], [-0.45, -0.45, -0.10], [-0.35, -0.58, -0.20], [-0.08, -0.62, -0.25]])
    c = curl[0]
    pts[1:5] = (1 - c) * ext + c * fold
    for f in range(1, 5):
        base = 1 + 4 * f
        mx, my = MCP[f]
        pts[base] = (mx, my, 0)
        ang = np.deg2rad(FAN[f] * fan_scale)
        d = np.array([np.sin(ang), -np.cos(ang), 0.0])
        z = np.array([0.0, 0.0, -1.0])
        p = pts[base].copy()
        phi = 0.0
        for k in range(3):
            phi += np.deg2rad(FLEX[k] * curl[f])
            p = p + SEG[f][k] * (np.cos(phi) * d + np.sin(phi) * z)
            pts[base + 1 + k] = p
    return pts


def place(local, wrist_xy, palm_px, angle_deg, is_left):
    p = local.copy()
    if is_left:
        p[:, 0] *= -1
    a = np.deg2rad(angle_deg)
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    p[:, :2] = p[:, :2] @ rot.T
    out = np.zeros_like(p)
    out[:, :2] = p[:, :2] * palm_px + np.asarray(wrist_xy)
    out[:, 2] = p[:, 2] * palm_px
    return out


def smooth_bump(t, start, dur):
    """0 -> 1 -> 0 dang hinh sin trong [start, start+dur]."""
    u = np.clip((t - start) / dur, 0, 1)
    return np.sin(np.pi * u)


def gen_sample(cls, subj, rng):
    t = np.linspace(0, 1, T)
    raw = np.zeros((T, 2, 21, 3), np.float32)
    mask = np.zeros((T, 2), np.float32)
    palm = subj["palm"] * rng.uniform(0.9, 1.1)
    start = rng.uniform(0.05, 0.35)
    dur = rng.uniform(0.35, 0.6) / subj["speed"]
    jitter = subj["tremor"]

    # Mac dinh: tay nao dung, tu the gi, vi tri, chuyen dong
    hands = []  # list (side, pose, base_xy, fn(t)->(dx,dy,scale,dangle))

    def static(_t):
        return 0.0, 0.0, 1.0, 0.0

    def punch(side):
        def f(_t):
            b = smooth_bump(_t, start, dur)
            return (0.08 if side == 0 else -0.08) * b, -0.04 * b, 1.0 + 0.55 * b, 0.0
        return f

    def push(side):
        def f(_t):
            b = smooth_bump(_t, start, dur)
            return (-0.06 if side == 0 else 0.06) * b, -0.03 * b, 1.0 + 0.45 * b, 0.0
        return f

    def poke(_t):
        b = smooth_bump(_t, start, dur * 0.7)
        return 0.0, -0.05 * b, 1.0 + 0.35 * b, 0.0

    def chop(_t):
        u = np.clip((_t - start) / dur, 0, 1)
        return 0.0, -0.18 + 0.38 * u, 1.0, 10 * u

    def raise_lower(_t):
        b = smooth_bump(_t, start * 0.5, min(0.9, dur * 1.6))
        return 0.0, -0.16 * b, 1.0, 0.0

    lx, rx = 0.5 - subj["sep"], 0.5 + subj["sep"]
    by = subj["y"]
    one_side = rng.integers(0, 2) if rng.random() > subj["right_bias"] else 1
    side_x = lx if one_side == 0 else rx

    if cls == 0:  # Thu The
        if rng.random() < 0.6:
            hands = [(0, "relax", (lx, by + 0.08), static), (1, "relax", (rx, by + 0.08), static)]
        else:
            hands = [(one_side, rng.choice(["relax", "open", "fist"]), (side_x, by + 0.05), static)]
    elif cls == 1:
        hands = [(0, "fist", (lx, by), punch(0))]
        if rng.random() < 0.5:
            hands.append((1, "fist", (rx, by + 0.05), static))
    elif cls == 2:
        hands = [(1, "fist", (rx, by), punch(1))]
        if rng.random() < 0.5:
            hands.append((0, "fist", (lx, by + 0.05), static))
    elif cls == 3:
        hands = [(0, "open", (lx + 0.05, by), push(0)), (1, "open", (rx - 0.05, by), push(1))]
    elif cls == 4:
        hands = [(one_side, "point", (side_x, by), poke)]
    elif cls == 5:
        hands = [(one_side, "v", (side_x, by - 0.03), static)]
    elif cls == 6:
        hands = [(0, "open", (0.5 - 0.09, by - 0.04), static), (1, "open", (0.5 + 0.09, by - 0.04), static)]
    elif cls == 7:
        hands = [(one_side, "knife", (side_x, by), chop)]
    elif cls == 8:
        hands = [(one_side, "three", (side_x, by + 0.05), raise_lower)]
        if rng.random() < 0.4:
            other = 1 - one_side
            hands.append((other, "three", (lx if other == 0 else rx, by + 0.05), raise_lower))

    for side, pose, (bx, byy), fn in hands:
        curl = np.clip(np.array(POSES[pose]) + rng.normal(0, 0.06, 5), 0, 1)
        fan = 0.4 if pose == "knife" else 1.0
        tilt = rng.normal(0, 8) + (-55 if pose == "knife" and side == 1 else 55 if pose == "knife" else 0)
        local = hand_template(curl, fan)
        bx += rng.normal(0, 0.03)
        byy += rng.normal(0, 0.03)
        drop = rng.random() < 0.15
        for i, ti in enumerate(t):
            dx, dy, sc, dang = fn(ti)
            pts = place(local, (bx + dx, byy + dy), palm * sc, tilt + dang, side == 0)
            pts[:, :2] += rng.normal(0, jitter, (21, 2))
            raw[i, side] = pts
            mask[i, side] = 1.0
        if drop:  # MediaPipe mat tay 1-3 khung
            s0 = rng.integers(0, T - 3)
            mask[s0:s0 + rng.integers(1, 4), side] = 0.0
    raw[mask < 0.5] = 0.0
    return raw, mask


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data_synthetic"))
    ap.add_argument("--subjects", type=int, default=3)
    ap.add_argument("--per-class", type=int, default=25)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    if os.path.isdir(args.out):
        shutil.rmtree(args.out)
    names = ["GiaLapA", "GiaLapB", "GiaLapC", "GiaLapD", "GiaLapE"][: args.subjects]
    n = 0
    for si, name in enumerate(names):
        subj = {"palm": rng.uniform(0.10, 0.16), "speed": rng.uniform(0.8, 1.25), "tremor": rng.uniform(0.001, 0.004),
                "sep": rng.uniform(0.13, 0.2), "y": rng.uniform(0.5, 0.62), "right_bias": rng.uniform(0.3, 0.7)}
        per = args.per_class if si == 0 else max(8, args.per_class // 2)
        for c in range(NUM_CLASSES):
            d = os.path.join(args.out, str(c))
            os.makedirs(d, exist_ok=True)
            for k in range(per):
                raw, mask = gen_sample(c, subj, rng)
                np.savez_compressed(os.path.join(d, f"{name}_{c}{k:03d}.npz"), raw=raw, mask=mask,
                                    t=np.linspace(0, 1, T).astype(np.float32), label=c, subject=name)
                n += 1
    print(f"[OK] Da sinh {n} mau gia lap ({len(names)} nguoi) vao {args.out}")


if __name__ == "__main__":
    main()

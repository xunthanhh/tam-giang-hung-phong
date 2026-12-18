"""
Trich dac trung chuoi khung xuong tay cho AI (dung chung khi HUAN LUYEN va khi CHOI REALTIME).

Dau vao 1 mau:
  raw  : (T, 2, 21, 3) toa do anh (0..1) cua tay Trai (0) / Phai (1)
  mask : (T, 2)        1 neu thay tay

Dac trung moi khung, moi tay (82 chieu) -> 2 tay + lien ket 2 tay = 166 chieu:
  - Hinh dang tay chuan hoa (goc = co tay, chia do dai long ban tay)  63
  - Vi tri co tay so voi trung binh cua cua so (don vi = long ban tay)  2
  - Vi tri tuyet doi co tay trong khung hinh (tru 0.5)                   2
  - Van toc co tay (don vi long ban tay / khung)                         2
  - Thay doi kich thuoc tay (dam ve camera -> tay to ra)                 1
  - Do gap 5 ngon (cos goc tai khop giua)                                5
  - Khoang cach 5 dau ngon -> co tay                                     5
  - Khoang cach chum cai-tro (pinch)                                     1
  - Co hien dien                                                         1
  + Khoang cach 2 co tay (dx, dy) don vi long ban tay                    2
"""
import numpy as np

SEQ_LEN = 30
FEAT_PER_HAND = 82
FEAT_DIM = FEAT_PER_HAND * 2 + 2

TIPS = [4, 8, 12, 16, 20]
# (goc, giua, ngon) de tinh goc gap moi ngon
FINGER_JOINTS = [(2, 3, 4), (5, 6, 7), (9, 10, 11), (13, 14, 15), (17, 18, 19)]


# ----------------------------------------------------------------------------
# Tien xu ly
# ----------------------------------------------------------------------------
def fill_gaps(raw: np.ndarray, mask: np.ndarray, max_gap: int = 4):
    """Noi suy cac doan mat tay ngan (<= max_gap khung) de chuoi muot hon."""
    raw = raw.copy()
    mask = mask.copy()
    T = raw.shape[0]
    for h in range(2):
        idx = np.where(mask[:, h] > 0.5)[0]
        if len(idx) < 2:
            continue
        for a, b in zip(idx[:-1], idx[1:]):
            gap = b - a - 1
            if 0 < gap <= max_gap:
                for k in range(1, gap + 1):
                    w = k / (gap + 1)
                    raw[a + k, h] = (1 - w) * raw[a, h] + w * raw[b, h]
                    mask[a + k, h] = 1.0
        # keo dai o 2 dau (toi da max_gap khung)
        first, last = idx[0], idx[-1]
        if 0 < first <= max_gap:
            raw[:first, h] = raw[first, h]
            mask[:first, h] = 1.0
        if 0 < T - 1 - last <= max_gap:
            raw[last + 1:, h] = raw[last, h]
            mask[last + 1:, h] = 1.0
    return raw, mask


def resample(raw: np.ndarray, mask: np.ndarray, length: int = SEQ_LEN):
    """Doi do dai chuoi ve `length` khung (noi suy tuyen tinh)."""
    T = raw.shape[0]
    if T == length:
        return raw, mask
    src = np.linspace(0, T - 1, length)
    i0 = np.floor(src).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    w = (src - i0)[:, None, None, None]
    out = (1 - w) * raw[i0] + w * raw[i1]
    m = np.minimum(mask[i0], mask[i1])
    return out.astype(np.float32), m.astype(np.float32)


# ----------------------------------------------------------------------------
# Dac trung
# ----------------------------------------------------------------------------
def _palm_len(pts):  # pts (..., 21, 3)
    return np.linalg.norm(pts[..., 9, :2] - pts[..., 0, :2], axis=-1)


def sequence_features(raw: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """(T,2,21,3), (T,2) -> (T, FEAT_DIM) float32."""
    raw = raw.astype(np.float32)
    mask = mask.astype(np.float32)
    T = raw.shape[0]
    feats = np.zeros((T, FEAT_DIM), np.float32)
    wrist_units = []

    for h in range(2):
        m = mask[:, h] > 0.5
        o = h * FEAT_PER_HAND
        if not m.any():
            wrist_units.append(None)
            continue
        pts = raw[:, h]  # (T,21,3)
        palm = np.maximum(_palm_len(pts), 1e-4)  # (T,)
        palm_ref = float(np.median(palm[m]))
        wrist = pts[:, 0, :2]

        # 1) hinh dang chuan hoa
        rel = (pts - pts[:, :1, :]) / palm[:, None, None]
        feats[:, o:o + 63] = rel.reshape(T, 63)
        # 2) vi tri co tay so voi trung binh cua so
        center = wrist[m].mean(axis=0)
        wpos = (wrist - center) / palm_ref
        feats[:, o + 63:o + 65] = wpos
        # 3) vi tri tuyet doi
        feats[:, o + 65:o + 67] = wrist - 0.5
        # 4) van toc co tay
        vel = np.zeros((T, 2), np.float32)
        vel[1:] = wpos[1:] - wpos[:-1]
        both = m.copy()
        both[1:] &= m[:-1]
        both[0] = False
        vel[~both] = 0.0
        feats[:, o + 67:o + 69] = vel
        # 5) thay doi kich thuoc tay (log ty le so voi trung vi)
        feats[:, o + 69] = np.log(palm / palm_ref)
        # 6) do gap ngon (cos goc)
        for f, (a, b, c) in enumerate(FINGER_JOINTS):
            v1 = rel[:, a] - rel[:, b]
            v2 = rel[:, c] - rel[:, b]
            cos = (v1 * v2).sum(-1) / (np.linalg.norm(v1, axis=-1) * np.linalg.norm(v2, axis=-1) + 1e-6)
            feats[:, o + 70 + f] = cos
        # 7) dau ngon -> co tay
        feats[:, o + 75:o + 80] = np.linalg.norm(rel[:, TIPS, :2], axis=-1)
        # 8) pinch
        feats[:, o + 80] = np.linalg.norm(rel[:, 4, :2] - rel[:, 8, :2], axis=-1)
        # 9) co hien dien
        feats[:, o + 81] = 1.0

        feats[~m, o:o + FEAT_PER_HAND] = 0.0
        wrist_units.append((wrist, palm_ref))

    # Lien ket 2 tay
    if wrist_units[0] is not None and wrist_units[1] is not None:
        both = (mask[:, 0] > 0.5) & (mask[:, 1] > 0.5)
        ref = 0.5 * (wrist_units[0][1] + wrist_units[1][1])
        d = (wrist_units[1][0] - wrist_units[0][0]) / ref
        d[~both] = 0.0
        feats[:, -2:] = d
    return feats


def sample_to_features(raw, mask, length: int = SEQ_LEN):
    raw, mask = fill_gaps(raw, mask)
    raw, mask = resample(raw, mask, length)
    return sequence_features(raw, mask)


# ----------------------------------------------------------------------------
# Tang cuong du lieu (thao tac tren toa do goc)
# ----------------------------------------------------------------------------
def mirror(raw: np.ndarray, mask: np.ndarray):
    """Lat ngang: x -> 1-x, doi tay Trai <-> Phai. (Nho doi nhan bang MIRROR_LABEL)."""
    r = raw[:, ::-1].copy()
    r[..., 0] = 1.0 - r[..., 0]
    m = mask[:, ::-1].copy()
    r[m < 0.5] = 0.0
    return r, m


def augment(raw: np.ndarray, mask: np.ndarray, rng: np.random.Generator):
    """Xoay nhe, co gian, tinh tien, co gian thoi gian, nhieu Gauss."""
    raw = raw.copy()
    mask = mask.copy()
    T = raw.shape[0]
    present = mask > 0.5

    # Xoay + co gian quanh tam khung hinh
    ang = np.deg2rad(rng.uniform(-15, 15))
    s = rng.uniform(0.85, 1.15)
    c, sn = np.cos(ang) * s, np.sin(ang) * s
    xy = raw[..., :2] - 0.5
    x2 = c * xy[..., 0] - sn * xy[..., 1]
    y2 = sn * xy[..., 0] + c * xy[..., 1]
    raw[..., 0] = x2 + 0.5 + rng.uniform(-0.06, 0.06)
    raw[..., 1] = y2 + 0.5 + rng.uniform(-0.06, 0.06)
    raw[..., 2] *= s

    # Co gian thoi gian 0.8x - 1.2x (cat/them dem cho du T khung)
    speed = rng.uniform(0.8, 1.2)
    n_src = int(round(T * speed))
    src = np.clip(np.linspace(0, T - 1, n_src), 0, T - 1)
    i0 = np.floor(src).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    w = (src - i0)[:, None, None, None]
    r2 = (1 - w) * raw[i0] + w * raw[i1]
    m2 = np.minimum(mask[i0], mask[i1])
    if n_src >= T:
        st = rng.integers(0, n_src - T + 1)
        raw, mask = r2[st:st + T], m2[st:st + T]
    else:
        pad = T - n_src
        before = rng.integers(0, pad + 1)
        after = pad - before
        raw = np.concatenate([np.repeat(r2[:1], before, 0), r2, np.repeat(r2[-1:], after, 0)])
        mask = np.concatenate([np.repeat(m2[:1], before, 0), m2, np.repeat(m2[-1:], after, 0)])

    # Nhieu Gauss nho (rung landmark)
    raw = raw + rng.normal(0, 0.003, raw.shape).astype(np.float32)
    # Thinh thoang lam mat tay 1-2 khung (mo phong MediaPipe bi hut)
    if rng.random() < 0.3:
        t = rng.integers(0, T)
        hsel = rng.integers(0, 2)
        mask[t:t + rng.integers(1, 3), hsel] = 0.0
    raw[mask < 0.5] = 0.0
    del present
    return raw.astype(np.float32), mask.astype(np.float32)

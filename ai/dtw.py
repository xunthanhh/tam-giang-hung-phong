"""
Baseline 2: DTW (Dynamic Time Warping) + kNN.
- Cai dat vector hoa bang numpy (tinh song song voi moi mau mau), co rang buoc Sakoe-Chiba.
- Ngoai nhan du doan con tra ve "diem giong mau" 0-100 de cham diem chieu thuc (che do Bai Su).
"""
import numpy as np


def dtw_batch(q: np.ndarray, refs: np.ndarray, band: int = 6) -> np.ndarray:
    """
    q    : (T, D)    chuoi can so khop
    refs : (N, T, D) N chuoi mau
    -> (N,) khoang cach DTW (chuan hoa theo do dai duong di)
    """
    N, T, _ = refs.shape
    # Ma tran chi phi (N, T, T): khoang cach Euclid giua khung i cua q va khung j cua mau
    cost = np.sqrt(((q[None, :, None, :] - refs[:, None, :, :]) ** 2).sum(-1) + 1e-12)
    INF = np.float32(1e12)
    D = np.full((N, T + 1, T + 1), INF, np.float32)
    D[:, 0, 0] = 0.0
    for i in range(1, T + 1):
        lo, hi = max(1, i - band), min(T, i + band)
        for j in range(lo, hi + 1):
            best = np.minimum(np.minimum(D[:, i - 1, j - 1], D[:, i - 1, j]), D[:, i, j - 1])
            D[:, i, j] = cost[:, i - 1, j - 1] + best
    return D[:, T, T] / (2 * T)


class DTWKNN:
    def __init__(self, k: int = 3, band: int = 6, max_templates_per_class: int = 40):
        self.k = k
        self.band = band
        self.max_per_class = max_templates_per_class

    def fit(self, X: np.ndarray, y: np.ndarray, seed: int = 0):
        rng = np.random.default_rng(seed)
        keep = []
        for c in np.unique(y):
            idx = np.where(y == c)[0]
            if len(idx) > self.max_per_class:
                idx = rng.choice(idx, self.max_per_class, replace=False)
            keep.extend(idx.tolist())
        keep = np.array(sorted(keep))
        self.X, self.y = X[keep].astype(np.float32), y[keep]
        self.classes = np.unique(y)
        # Thang diem: khoang cach trung vi giua cac mau cung lop (de doi ra diem 0-100)
        d_in = []
        for c in self.classes:
            idx = np.where(self.y == c)[0][:6]
            for a in idx[:3]:
                d = dtw_batch(self.X[a], self.X[idx], self.band)
                d_in.extend(d[d > 0].tolist())
        self.scale = float(np.median(d_in)) if d_in else 1.0
        return self

    def predict_one(self, x: np.ndarray):
        d = dtw_batch(x.astype(np.float32), self.X, self.band)
        order = np.argsort(d)[: self.k]
        votes = {}
        for r, i in enumerate(order):
            votes[self.y[i]] = votes.get(self.y[i], 0.0) + 1.0 / (1.0 + d[i])
        label = max(votes, key=votes.get)
        best_d = d[order[0]]
        score = float(np.clip(100 * np.exp(-0.7 * best_d / max(self.scale, 1e-6)) + 15, 0, 100))
        return int(label), score, d

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.array([self.predict_one(x)[0] for x in X])

    def save(self, path: str, mean, std):
        np.savez_compressed(path, X=self.X, y=self.y, k=self.k, band=self.band, scale=self.scale,
                            mean=mean, std=std)

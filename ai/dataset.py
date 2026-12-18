"""Doc du lieu .npz (tu record_dataset.py) va chia tap Train / Test."""
import glob
import os
from collections import Counter
from dataclasses import dataclass

import numpy as np

from perception.action_set import NUM_CLASSES
from perception.features import SEQ_LEN, fill_gaps, resample


@dataclass
class Sample:
    raw: np.ndarray   # (SEQ_LEN, 2, 21, 3)
    mask: np.ndarray  # (SEQ_LEN, 2)
    label: int
    subject: str
    path: str


def load_dataset(data_dir: str) -> list[Sample]:
    samples, skipped_legacy = [], 0
    for cid in range(NUM_CLASSES):
        cdir = os.path.join(data_dir, str(cid))
        if not os.path.isdir(cdir):
            continue
        skipped_legacy += len(glob.glob(os.path.join(cdir, "*.npy")))
        for p in sorted(glob.glob(os.path.join(cdir, "*.npz"))):
            d = np.load(p, allow_pickle=False)
            raw, mask = d["raw"].astype(np.float32), d["mask"].astype(np.float32)
            raw, mask = fill_gaps(raw, mask)
            raw, mask = resample(raw, mask, SEQ_LEN)
            subj = str(d["subject"]) if "subject" in d else os.path.basename(p).split("_")[0]
            samples.append(Sample(raw, mask, cid, subj, p))
    if skipped_legacy:
        print(f"[!] Bo qua {skipped_legacy} file .npy dinh dang cu (khong co toa do goc). "
              f"Hay thu lai bang record_dataset.py ban moi.")
    return samples


def summarize(samples: list[Sample]) -> str:
    by_cls = Counter(s.label for s in samples)
    by_subj = Counter(s.subject for s in samples)
    lines = [f"Tong {len(samples)} mau | {len(by_subj)} nguoi: " +
             ", ".join(f"{k}={v}" for k, v in by_subj.most_common())]
    lines.append("Theo chieu: " + ", ".join(f"{c}:{by_cls.get(c, 0)}" for c in range(NUM_CLASSES)))
    return "\n".join(lines)


def split_dataset(samples, test_subjects=None, test_ratio=0.2, seed=42):
    """
    - Neu chi dinh test_subjects (hoac co >= 2 nguoi): chia THEO NGUOI (subject-independent)
      -> nguoi trong tap Test KHONG xuat hien khi train (dung chuan bao cao).
    - Neu chi co 1 nguoi: chia ngau nhien phan tang 80/20 theo tung chieu.
    Tra ve (train, test, mo_ta_cach_chia).
    """
    subjects = Counter(s.subject for s in samples)
    if test_subjects is None and len(subjects) >= 2:
        main_subject = subjects.most_common(1)[0][0]
        test_subjects = [s for s in subjects if s != main_subject]
    if test_subjects:
        ts = set(test_subjects)
        train = [s for s in samples if s.subject not in ts]
        test = [s for s in samples if s.subject in ts]
        if train and test:
            return train, test, f"Chia theo NGUOI: Test = {sorted(ts)}, Train = {sorted(set(subjects) - ts)}"
        print("[!] Chia theo nguoi that bai (tap rong) -> chuyen sang chia ngau nhien.")

    rng = np.random.default_rng(seed)
    train, test = [], []
    for c in range(NUM_CLASSES):
        cs = [s for s in samples if s.label == c]
        rng.shuffle(cs)
        n_test = max(1, int(round(len(cs) * test_ratio))) if len(cs) >= 2 else 0
        test += cs[:n_test]
        train += cs[n_test:]
    return train, test, f"Chia NGAU NHIEN phan tang {int((1 - test_ratio) * 100)}/{int(test_ratio * 100)} (1 nguoi)"

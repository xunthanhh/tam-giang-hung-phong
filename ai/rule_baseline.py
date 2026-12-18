"""Baseline 1: Bo luat hinh hoc (RuleGestureClassifier cua game) ap dung len ca chuoi 30 khung."""
from collections import Counter

import numpy as np

from perception.action_set import RULE_TO_ID
from perception.gesture_classifier import RuleGestureClassifier


def rule_predict_sequence(raw: np.ndarray, mask: np.ndarray, min_ratio: float = 0.3) -> int:
    clf = RuleGestureClassifier()
    votes = []
    for t in range(raw.shape[0]):
        hands = {
            "L": raw[t, 0] if mask[t, 0] > 0.5 else None,
            "R": raw[t, 1] if mask[t, 1] > 0.5 else None,
        }
        res = clf.predict(hands)
        act = res["action"]
        if act == "Truc Quyen":
            votes.append(1 if res["side"] == "L" else 2)
        else:
            votes.append(RULE_TO_ID.get(act, 0))
    non_idle = [v for v in votes if v != 0]
    if len(non_idle) >= min_ratio * len(votes):
        return Counter(non_idle).most_common(1)[0][0]
    return 0


def rule_predict_batch(raws, masks):
    return np.array([rule_predict_sequence(r, m) for r, m in zip(raws, masks)])

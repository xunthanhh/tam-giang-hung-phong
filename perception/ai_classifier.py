"""
Bo nhan dang chieu bang AI (LSTM) chay REALTIME - dung trong game / live_test.

Cach dung:
    clf = LSTMActionClassifier("models/lstm_actions.pt")
    res = clf.push(hands)   # hands = {"L": (21,3) | None, "R": ...} tu HandTracker.process
    res -> {"action": "Kiem Quyet", "id": 5, "conf": 0.93, "probs": [...], "fired": True/False}

Hau xu ly chong "bam nham" (theo thiet ke muc 6.2):
  - Cua so truot 30 khung, suy luan moi `stride` khung
  - Nguong tu tin >= 0.7, cung 1 nhan trong `votes` lan suy luan lien tiep moi chot
  - Cooldown 0.4s giua 2 lan "fired" cua chieu dong
"""
import time
from collections import deque

import numpy as np

from perception.features import SEQ_LEN, fill_gaps, sequence_features


class LSTMActionClassifier:
    def __init__(self, model_path: str, stride: int = 3, conf_th: float = 0.7, votes: int = 3, cooldown: float = 0.4):
        import torch

        from ai.lstm_model import load_lstm

        self.torch = torch
        torch.set_num_threads(1)
        self.model, mean, std, self.class_names, self.cfg = load_lstm(model_path)
        self.mean = np.asarray(mean, np.float32)
        self.std = np.asarray(std, np.float32)
        self.stride, self.conf_th, self.votes, self.cooldown = stride, conf_th, votes, cooldown
        self.buf_raw = deque(maxlen=SEQ_LEN)
        self.buf_mask = deque(maxlen=SEQ_LEN)
        self.hist = deque(maxlen=votes)
        self.n = 0
        self.last_fire_t = 0.0
        self.last_fired_id = None
        self.state = {"action": "Thu The", "id": 0, "conf": 0.0, "probs": np.zeros(len(self.class_names)),
                      "fired": False, "latency_ms": 0.0}

    def reset(self):
        self.buf_raw.clear()
        self.buf_mask.clear()
        self.hist.clear()
        self.n = 0
        self.last_fired_id = None
        self.last_fire_t = 0.
        self.state.update(action="Thu The", id=0, conf=0., fired=False)
        self.state["probs"].fill(0.)

    def push(self, hands: dict) -> dict:
        raw = np.zeros((2, 21, 3), np.float32)
        m = np.zeros(2, np.float32)
        for i, side in enumerate(("L", "R")):
            if hands.get(side) is not None:
                raw[i] = hands[side]
                m[i] = 1.0
        self.buf_raw.append(raw)
        self.buf_mask.append(m)
        self.n += 1
        self.state["fired"] = False
        if len(self.buf_raw) < SEQ_LEN or self.n % self.stride:
            return self.state

        t0 = time.perf_counter()
        r, mk = fill_gaps(np.stack(self.buf_raw), np.stack(self.buf_mask))
        if mk.max() < 0.5:
            self.hist.clear()
            self.state.update(action="Thu The", id=0, conf=0.0)
            return self.state
        x = (sequence_features(r, mk) - self.mean) / self.std
        with self.torch.no_grad():
            logits = self.model(self.torch.from_numpy(x[None].astype(np.float32)))
            probs = self.torch.softmax(logits, -1)[0].numpy()
        cid = int(probs.argmax())
        conf = float(probs[cid])
        self.hist.append(cid if conf >= self.conf_th else -1)
        self.state["probs"] = probs
        self.state["latency_ms"] = (time.perf_counter() - t0) * 1000

        stable = len(self.hist) == self.votes and len(set(self.hist)) == 1 and self.hist[0] >= 0
        if stable:
            self.state.update(action=self.class_names[cid], id=cid, conf=conf)
            now = time.time()
            if cid != 0 and (now - self.last_fire_t > self.cooldown or cid != self.last_fired_id):
                self.state["fired"] = True
                self.last_fire_t = now
                self.last_fired_id = cid
        else:
            self.state.update(action="Thu The", id=0, conf=0.)
        return self.state

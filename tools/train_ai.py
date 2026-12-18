"""
HUAN LUYEN & SO SANH 3 MO HINH: Rule-based vs DTW+kNN vs LSTM.

Chay:
  python tools/train_ai.py                       # dung du lieu that trong data/
  python tools/train_ai.py --data data_synthetic # thu voi du lieu gia lap
  python tools/train_ai.py --test-subjects Lan,Huy   # chi dinh nguoi lam tap Test

Ket qua:
  models/lstm_actions.pt, models/dtw_templates.npz   (dung cho game / live_test)
  reports/  : confusion_*.png, model_comparison.png, per_class_f1.png,
              lstm_training_curve.png, metrics.json, BAO_CAO_KET_QUA.md
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ai.dataset import load_dataset, split_dataset, summarize
from ai.dtw import DTWKNN
from ai.rule_baseline import rule_predict_batch
from perception.action_set import CLASS_NAMES, MIRROR_LABEL, NUM_CLASSES
from perception.features import FEAT_DIM, augment, mirror, sequence_features


# ----------------------------------------------------------------------------
# Do do
# ----------------------------------------------------------------------------
def confusion(y_true, y_pred, n=NUM_CLASSES):
    cm = np.zeros((n, n), int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    return cm


def metrics_from_cm(cm):
    tp = np.diag(cm).astype(float)
    prec = tp / np.maximum(cm.sum(0), 1)
    rec = tp / np.maximum(cm.sum(1), 1)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-9)
    present = cm.sum(1) > 0
    return {
        "accuracy": float(tp.sum() / max(cm.sum(), 1)),
        "macro_f1": float(f1[present].mean()) if present.any() else 0.0,
        "precision": prec.tolist(), "recall": rec.tolist(), "f1": f1.tolist(),
    }


# ----------------------------------------------------------------------------
# Ve bieu do
# ----------------------------------------------------------------------------
def plot_confusion(cm, title, path):
    cmn = cm / np.maximum(cm.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(8.5, 7.2))
    im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(NUM_CLASSES), CLASS_NAMES, rotation=40, ha="right", fontsize=9)
    ax.set_yticks(range(NUM_CLASSES), CLASS_NAMES, fontsize=9)
    for i in range(NUM_CLASSES):
        for j in range(NUM_CLASSES):
            if cm[i, j]:
                ax.text(j, i, f"{cmn[i, j] * 100:.0f}%\n({cm[i, j]})", ha="center", va="center", fontsize=7,
                        color="white" if cmn[i, j] > 0.55 else "black")
    ax.set_xlabel("Du doan")
    ax.set_ylabel("Thuc te")
    ax.set_title(title)
    fig.colorbar(im, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_comparison(results, path):
    names = list(results)
    acc = [results[n]["accuracy"] * 100 for n in names]
    f1 = [results[n]["macro_f1"] * 100 for n in names]
    ms = [results[n]["ms_per_sample"] for n in names]
    x = np.arange(len(names))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.3), gridspec_kw={"width_ratios": [2, 1]})
    b1 = a1.bar(x - 0.18, acc, 0.36, label="Accuracy", color="#3b82f6")
    b2 = a1.bar(x + 0.18, f1, 0.36, label="Macro-F1", color="#f59e0b")
    a1.bar_label(b1, fmt="%.1f", fontsize=8)
    a1.bar_label(b2, fmt="%.1f", fontsize=8)
    a1.set_xticks(x, names)
    a1.set_ylim(0, 108)
    a1.set_ylabel("%")
    a1.set_title("Do chinh xac tren tap Test")
    a1.legend(loc="lower right")
    b3 = a2.bar(x, ms, color="#10b981")
    a2.bar_label(b3, fmt="%.2f", fontsize=8)
    a2.set_xticks(x, names)
    a2.set_ylabel("ms / mau")
    a2.set_title("Thoi gian suy luan (CPU)")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_per_class(results, path):
    names = list(results)
    w = 0.8 / len(names)
    x = np.arange(NUM_CLASSES)
    fig, ax = plt.subplots(figsize=(12, 4.5))
    for k, n in enumerate(names):
        ax.bar(x + (k - (len(names) - 1) / 2) * w, np.array(results[n]["f1"]) * 100, w, label=n)
    ax.set_xticks(x, CLASS_NAMES, rotation=25, ha="right")
    ax.set_ylabel("F1 (%)")
    ax.set_ylim(0, 105)
    ax.set_title("F1 theo tung chieu")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_curve(hist, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    ep = np.arange(1, len(hist["train_loss"]) + 1)
    a1.plot(ep, hist["train_loss"], label="Train")
    a1.plot(ep, hist["val_loss"], label="Validation")
    a1.set_title("Loss")
    a1.set_xlabel("Epoch")
    a1.legend()
    a2.plot(ep, np.array(hist["train_acc"]) * 100, label="Train")
    a2.plot(ep, np.array(hist["val_acc"]) * 100, label="Validation")
    a2.axvline(hist["best_epoch"], ls="--", c="gray", label=f"Best ep {hist['best_epoch']}")
    a2.set_title("Accuracy (%)")
    a2.set_xlabel("Epoch")
    a2.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


# ----------------------------------------------------------------------------
# Huan luyen LSTM
# ----------------------------------------------------------------------------
def train_lstm(train, val, mean, std, args, log):
    import torch
    import torch.nn as nn

    from ai.lstm_model import ActionLSTM

    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    model = ActionLSTM(FEAT_DIM, NUM_CLASSES, args.hidden, args.layers, args.dropout)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.05)

    def norm(f):
        return (f - mean) / std

    Xv = torch.tensor(np.stack([norm(sequence_features(s.raw, s.mask)) for s in val])) if val else None
    yv = torch.tensor([s.label for s in val]) if val else None

    def make_epoch():
        X, y = [], []
        for s in train:
            raw, m, lab = s.raw, s.mask, s.label
            if rng.random() < 0.5:
                raw, m = mirror(raw, m)
                lab = MIRROR_LABEL[lab]
            if rng.random() < 0.85:
                raw, m = augment(raw, m, rng)
            X.append(norm(sequence_features(raw, m)))
            y.append(lab)
        return torch.tensor(np.stack(X)), torch.tensor(y)

    hist = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": [], "best_epoch": 0}
    best = (-1.0, 1e9)
    best_state = None
    patience = 0
    for ep in range(1, args.epochs + 1):
        model.train()
        X, y = make_epoch()
        perm = torch.randperm(len(X))
        tl, tc = 0.0, 0
        for i in range(0, len(X), args.batch):
            idx = perm[i:i + args.batch]
            out = model(X[idx])
            loss = lossf(out, y[idx])
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tl += loss.item() * len(idx)
            tc += (out.argmax(1) == y[idx]).sum().item()
        sched.step()
        model.eval()
        with torch.no_grad():
            if Xv is not None:
                ov = model(Xv)
                vl = lossf(ov, yv).item()
                va = (ov.argmax(1) == yv).float().mean().item()
            else:
                vl, va = tl / len(X), tc / len(X)
        hist["train_loss"].append(tl / len(X))
        hist["train_acc"].append(tc / len(X))
        hist["val_loss"].append(vl)
        hist["val_acc"].append(va)
        if va > best[0] or (va == best[0] and vl < best[1]):
            best = (va, vl)
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            hist["best_epoch"] = ep
            patience = 0
        else:
            patience += 1
        if ep % 10 == 0 or ep == 1:
            log(f"  ep {ep:3d} | train loss {tl / len(X):.3f} acc {tc / len(X) * 100:5.1f}% | "
                f"val loss {vl:.3f} acc {va * 100:5.1f}%")
        if patience >= args.patience:
            log(f"  Dung som tai epoch {ep} (val khong cai thien {args.patience} epoch)")
            break
    model.load_state_dict(best_state)
    model.eval()
    return model, hist


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(ROOT, "data"))
    ap.add_argument("--test-subjects", default=None, help="Ten nguoi lam tap Test, cach nhau dau phay")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports"))
    ap.add_argument("--models", default=os.path.join(ROOT, "models"))
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--patience", type=int, default=35)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--hidden", type=int, default=128)
    ap.add_argument("--layers", type=int, default=2)
    ap.add_argument("--dropout", type=float, default=0.3)
    ap.add_argument("--dtw-k", type=int, default=3)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--skip", default="", help="Bo qua mo hinh: rule,dtw,lstm")
    args = ap.parse_args()
    skip = set(x.strip() for x in args.skip.split(",") if x.strip())

    os.makedirs(args.out, exist_ok=True)
    os.makedirs(args.models, exist_ok=True)
    log_lines = []

    def log(s=""):
        print(s)
        log_lines.append(s)

    samples = load_dataset(args.data)
    if len(samples) < NUM_CLASSES * 2:
        print(f"[X] Qua it du lieu ({len(samples)} mau) trong {args.data}.\n"
              f"    Hay chay record.bat de thu (>= 20 mau/chieu), hoac thu nhanh:\n"
              f"    python tools/make_synthetic_data.py && python tools/train_ai.py --data data_synthetic")
        return
    log(summarize(samples))
    ts = [s.strip() for s in args.test_subjects.split(",")] if args.test_subjects else None
    train_all, test, split_desc = split_dataset(samples, ts, seed=args.seed)
    log(split_desc)

    # Tach validation tu train (de dung som LSTM) - phan tang theo chieu
    rng = np.random.default_rng(args.seed)
    train, val = [], []
    for c in range(NUM_CLASSES):
        cs = [s for s in train_all if s.label == c]
        rng.shuffle(cs)
        nv = int(round(len(cs) * 0.15)) if len(cs) >= 5 else 0
        val += cs[:nv]
        train += cs[nv:]
    log(f"Train {len(train)} | Val {len(val)} | Test {len(test)}")
    y_test = np.array([s.label for s in test])

    # Chuan hoa dac trung (mean/std tinh tren train + ban lat guong)
    feats_train = [sequence_features(s.raw, s.mask) for s in train_all]
    feats_train += [sequence_features(*mirror(s.raw, s.mask)) for s in train_all]
    allf = np.concatenate(feats_train)
    mean = allf.mean(0).astype(np.float32)
    std = allf.std(0).astype(np.float32)
    std[std < 1e-3] = 1.0
    X_test = np.stack([(sequence_features(s.raw, s.mask) - mean) / std for s in test])

    results, preds = {}, {}

    # ---- 1) Rule-based ----
    if "rule" not in skip:
        log("\n[1/3] Rule-based (bo luat hinh hoc cua game)...")
        t0 = time.perf_counter()
        p = rule_predict_batch([s.raw for s in test], [s.mask for s in test])
        ms = (time.perf_counter() - t0) * 1000 / len(test)
        preds["Rule-based"] = p
        results["Rule-based"] = {**metrics_from_cm(confusion(y_test, p)), "ms_per_sample": ms}
        log(f"  Accuracy {results['Rule-based']['accuracy'] * 100:.1f}% | Macro-F1 "
            f"{results['Rule-based']['macro_f1'] * 100:.1f}% | {ms:.2f} ms/mau")

    # ---- 2) DTW + kNN ----
    if "dtw" not in skip:
        log(f"\n[2/3] DTW + kNN (k={args.dtw_k})...")
        Xtr = np.stack([(f - mean) / std for f in feats_train])
        ytr = np.array([s.label for s in train_all] + [MIRROR_LABEL[s.label] for s in train_all])
        dtw = DTWKNN(k=args.dtw_k).fit(Xtr, ytr, seed=args.seed)
        t0 = time.perf_counter()
        p = dtw.predict(X_test)
        ms = (time.perf_counter() - t0) * 1000 / len(test)
        preds["DTW+kNN"] = p
        results["DTW+kNN"] = {**metrics_from_cm(confusion(y_test, p)), "ms_per_sample": ms}
        dtw.save(os.path.join(args.models, "dtw_templates.npz"), mean, std)
        log(f"  Accuracy {results['DTW+kNN']['accuracy'] * 100:.1f}% | Macro-F1 "
            f"{results['DTW+kNN']['macro_f1'] * 100:.1f}% | {ms:.2f} ms/mau | {len(dtw.y)} mau mau")

    # ---- 3) LSTM ----
    hist = None
    if "lstm" not in skip:
        try:
            import torch
        except ImportError:
            log("\n[3/3] Bo qua LSTM: chua cai PyTorch (pip install torch --index-url "
                "https://download.pytorch.org/whl/cpu)")
            torch = None
        if torch is not None:
            from ai.lstm_model import save_lstm

            log(f"\n[3/3] LSTM {args.layers} lop x {args.hidden} don vi, toi da {args.epochs} epoch...")
            t_train = time.perf_counter()
            model, hist = train_lstm(train, val, mean, std, args, log)
            log(f"  Thoi gian huan luyen: {time.perf_counter() - t_train:.1f}s, best epoch {hist['best_epoch']}")
            torch.set_num_threads(1)
            with torch.no_grad():
                xt = torch.tensor(X_test, dtype=torch.float32)
                model(xt[:1])  # khoi dong
                t0 = time.perf_counter()
                for i in range(len(xt)):  # do tung mau nhu khi choi realtime
                    model(xt[i:i + 1])
                ms = (time.perf_counter() - t0) * 1000 / len(xt)
                p = model(xt).argmax(1).numpy()
            preds["LSTM"] = p
            results["LSTM"] = {**metrics_from_cm(confusion(y_test, p)), "ms_per_sample": ms,
                               "best_epoch": hist["best_epoch"]}
            cfg = {"in_dim": FEAT_DIM, "num_classes": NUM_CLASSES, "hidden": args.hidden,
                   "layers": args.layers, "seq_len": 30, "trained_at": datetime.now().isoformat(),
                   "data": os.path.abspath(args.data), "test_accuracy": results["LSTM"]["accuracy"]}
            save_lstm(os.path.join(args.models, "lstm_actions.pt"), model, mean, std, CLASS_NAMES, cfg)
            plot_curve(hist, os.path.join(args.out, "lstm_training_curve.png"))
            log(f"  Accuracy {results['LSTM']['accuracy'] * 100:.1f}% | Macro-F1 "
                f"{results['LSTM']['macro_f1'] * 100:.1f}% | {ms:.2f} ms/mau")

    # ---- Bieu do & bao cao ----
    for name, p in preds.items():
        tag = name.lower().replace("+", "_").replace("-", "_")
        plot_confusion(confusion(y_test, p), f"Ma tran nham lan - {name} "
                       f"(Acc {results[name]['accuracy'] * 100:.1f}%)", os.path.join(args.out, f"confusion_{tag}.png"))
    if results:
        plot_comparison(results, os.path.join(args.out, "model_comparison.png"))
        plot_per_class(results, os.path.join(args.out, "per_class_f1.png"))

    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"split": split_desc, "n_train": len(train), "n_val": len(val), "n_test": len(test),
                   "data": os.path.abspath(args.data), "results": results}, f, indent=2, ensure_ascii=False)
    write_report(args, split_desc, samples, train, val, test, results, preds, y_test, log_lines)
    log(f"\n[OK] Xong! Xem bao cao: {os.path.join(args.out, 'BAO_CAO_KET_QUA.md')}")


def write_report(args, split_desc, samples, train, val, test, results, preds, y_test, log_lines):
    is_syn = "synthetic" in os.path.basename(os.path.abspath(args.data)).lower()
    L = ["# Báo cáo kết quả huấn luyện — Võ Lâm Truyền Kỳ", "",
         f"*Tạo lúc {datetime.now():%d/%m/%Y %H:%M}* — dữ liệu: `{os.path.relpath(args.data, ROOT)}`", ""]
    if is_syn:
        L += ["> [!WARNING]", "> Đây là kết quả trên **dữ liệu GIẢ LẬP** (chỉ để kiểm tra pipeline). "
              "Không đưa số liệu này vào báo cáo — hãy thu dữ liệu thật bằng `record.bat` rồi train lại.", ""]
    L += ["## 1. Dữ liệu", "", "| Chiêu | Tổng | Train | Val | Test |", "|---|---|---|---|---|"]
    for c in range(NUM_CLASSES):
        L.append(f"| {c}. {CLASS_NAMES[c]} | {sum(s.label == c for s in samples)} | "
                 f"{sum(s.label == c for s in train)} | {sum(s.label == c for s in val)} | "
                 f"{sum(s.label == c for s in test)} |")
    L += ["", f"**Cách chia:** {split_desc}", "",
          "Tăng cường dữ liệu khi train LSTM: lật gương (đổi Trái↔Phải), xoay ±15°, co giãn 0.85–1.15×, "
          "tịnh tiến, co giãn thời gian 0.8–1.2×, nhiễu Gauss, mất tay ngẫu nhiên 1–2 khung.", "",
          "## 2. So sánh mô hình (tập Test)", "",
          "| Mô hình | Accuracy | Macro-F1 | Suy luận (ms/mẫu) |", "|---|---|---|---|"]
    for n, r in results.items():
        L.append(f"| {n} | {r['accuracy'] * 100:.1f}% | {r['macro_f1'] * 100:.1f}% | {r['ms_per_sample']:.2f} |")
    L += ["", "![So sánh](model_comparison.png)", "", "![F1 từng chiêu](per_class_f1.png)", "",
          "## 3. F1 từng chiêu", "", "| Chiêu | " + " | ".join(results) + " |",
          "|---|" + "---|" * len(results)]
    for c in range(NUM_CLASSES):
        L.append(f"| {CLASS_NAMES[c]} | " + " | ".join(f"{results[n]['f1'][c] * 100:.0f}%" for n in results) + " |")
    L += ["", "## 4. Ma trận nhầm lẫn", ""]
    for n in preds:
        tag = n.lower().replace("+", "_").replace("-", "_")
        L += [f"### {n}", "", f"![{n}](confusion_{tag}.png)", ""]
    if "LSTM" in results:
        L += ["## 5. Quá trình huấn luyện LSTM", "", "![Learning curve](lstm_training_curve.png)", ""]
    L += ["## 6. Nhận xét gợi ý (tự chỉnh theo số liệu thật)", "",
          "- **Rule-based** không cần dữ liệu nhưng **không có luật cho Phách Chưởng** và không phân biệt rõ "
          "Trực Quyền với Thủ Thế khi tay di chuyển chậm → điểm thấp ở các chiêu động.",
          "- **DTW+kNN** học được từ ít mẫu, cho điểm “giống mẫu” dùng chấm điểm chiêu, nhưng chậm dần khi "
          "nhiều mẫu và nhạy với khác biệt giữa người quay.",
          "- **LSTM** học được cả hình dạng tay lẫn quỹ đạo chuyển động, nhanh khi suy luận (~1 ms) → dùng làm "
          "mô hình chính trong game.", ""]
    wrong = []
    for n, p in preds.items():
        for s, yt, yp in zip(test, y_test, p):
            if yt != yp:
                wrong.append(f"| {n} | `{os.path.relpath(s.path, ROOT)}` | {CLASS_NAMES[yt]} | {CLASS_NAMES[yp]} |")
    if wrong:
        L += ["## 7. Mẫu bị nhận sai (để kiểm tra lại dữ liệu)", "",
              "| Mô hình | File | Thực tế | Dự đoán |", "|---|---|---|---|"] + wrong[:40] + [""]
    L += ["## 8. Log", "", "```text"] + log_lines + ["```", ""]
    with open(os.path.join(args.out, "BAO_CAO_KET_QUA.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()

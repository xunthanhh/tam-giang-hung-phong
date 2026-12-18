"""Mo hinh 3: LSTM 2 lop (128 don vi) nhan dang chuoi khung xuong tay."""
import torch
import torch.nn as nn


class ActionLSTM(nn.Module):
    def __init__(self, in_dim: int, num_classes: int, hidden: int = 128, layers: int = 2, dropout: float = 0.3):
        super().__init__()
        self.inp = nn.Sequential(nn.Linear(in_dim, hidden), nn.LayerNorm(hidden), nn.GELU(), nn.Dropout(dropout))
        self.lstm = nn.LSTM(hidden, hidden, num_layers=layers, batch_first=True,
                            dropout=dropout if layers > 1 else 0.0)
        self.head = nn.Sequential(nn.Linear(hidden * 2, hidden), nn.GELU(), nn.Dropout(dropout),
                                  nn.Linear(hidden, num_classes))

    def forward(self, x):  # x: (B, T, D)
        h = self.inp(x)
        out, _ = self.lstm(h)
        # Ket hop trang thai cuoi + trung binh theo thoi gian (on dinh hon voi chieu tinh)
        z = torch.cat([out[:, -1], out.mean(dim=1)], dim=-1)
        return self.head(z)


def save_lstm(path, model, mean, std, class_names, cfg):
    torch.save({"state_dict": model.state_dict(), "mean": mean, "std": std,
                "class_names": class_names, "cfg": cfg}, path)


def load_lstm(path, device="cpu"):
    ck = torch.load(path, map_location=device, weights_only=False)
    cfg = ck["cfg"]
    model = ActionLSTM(cfg["in_dim"], cfg["num_classes"], cfg["hidden"], cfg["layers"], 0.0)
    model.load_state_dict(ck["state_dict"])
    model.eval()
    return model, ck["mean"], ck["std"], ck["class_names"], cfg

"""A small PyTorch "fusion" model: one block per input type, joined, one output.

Used by models/final.py (Phase E row G); not run on its own.

    text (6 simple + text score + 384 MiniLM) ─┐
    handcrafted video+audio (19)  ─┤
    CLIP all + hook (1024)        ─┼─> each: Linear -> GELU -> Dropout (to 32 numbers)
    speech MiniLM (384) + flag    ─┘        joined (4 x 32) -> Linear -> GELU -> Linear -> sigmoid -> ECR

Why this shape: each input type has very different size and scale; giving each its own small block
lets the model squeeze each into the same 32 numbers before mixing them.
With ~3,000 training videos the model must stay small, so: dropout, weight decay, early stopping.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from virallens.features.tabular import FEATURES as TABULAR
from virallens.models.ablation import HANDCRAFTED
from virallens.models.evaluate import evaluate

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
MODEL_OUT = ROOT / "models" / "fusion.pt"
SEED, HIDDEN, DROPOUT = 42, 32, 0.3
MAX_EPOCHS, PATIENCE, BATCH, LR, WEIGHT_DECAY = 300, 25, 128, 1e-3, 1e-2


def blocks_from(df: pd.DataFrame) -> dict[str, list[str]]:
    return {
        # the text model's (out-of-fold) score carries TF-IDF's signal; MiniLM gives the meaning
        "text": TABULAR + ["text_score"] + [c for c in df.columns if c.startswith("txt_")],
        "handcrafted": HANDCRAFTED,
        "clip": [c for c in df.columns if c.startswith("clip_all_") or c.startswith("clip_hook_")],
        "speech": [c for c in df.columns if c.startswith("asr_")] + ["has_speech"],
    }


class Fusion(nn.Module):
    def __init__(self, sizes: dict[str, int], hidden: int = HIDDEN, dropout: float = DROPOUT):
        super().__init__()
        # One encoder per input type. LayerNorm first: puts each block on a similar scale.
        self.encoders = nn.ModuleDict(
            {
                name: nn.Sequential(nn.LayerNorm(d), nn.Linear(d, hidden), nn.GELU(), nn.Dropout(dropout))
                for name, d in sizes.items()
            }
        )
        self.head = nn.Sequential(
            nn.Linear(hidden * len(sizes), hidden), nn.GELU(), nn.Dropout(dropout), nn.Linear(hidden, 1)
        )

    def forward(self, xs: dict[str, torch.Tensor]) -> torch.Tensor:
        joined = torch.cat([enc(xs[name]) for name, enc in self.encoders.items()], dim=1)
        return torch.sigmoid(self.head(joined)).squeeze(1)  # sigmoid keeps outputs in 0..1, like ECR


def tensors(df: pd.DataFrame, blocks: dict[str, list[str]], stats: dict, dev: str) -> dict[str, torch.Tensor]:
    out = {}
    for name, cols in blocks.items():
        x = df[cols].to_numpy(np.float32)
        mean, std = stats[name]
        x = np.nan_to_num((x - mean) / std)  # standardise with TRAIN statistics; missing -> 0 (the train mean)
        out[name] = torch.tensor(x, device=dev)
    return out


def predict(model, xs) -> np.ndarray:
    model.eval()
    with torch.no_grad():
        return model(xs).cpu().numpy()


def fit(parts: dict[str, pd.DataFrame], hidden: int = HIDDEN, dropout: float = DROPOUT, lr: float = LR) -> dict:
    """Train on parts["train"], early-stop on val SROCC. Returns the model, its inputs and val predictions."""
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = "cpu"  # small model, small data: CPU is fast enough and gives repeatable results
    blocks = blocks_from(parts["train"])
    stats = {}
    for name, cols in blocks.items():
        x = parts["train"][cols].to_numpy(np.float32)
        stats[name] = (np.nanmean(x, axis=0), np.nanstd(x, axis=0) + 1e-6)
    X = {s: tensors(p, blocks, stats, dev) for s, p in parts.items()}
    y_train = torch.tensor(parts["train"]["ECR"].to_numpy(np.float32), device=dev)
    model = Fusion({k: len(v) for k, v in blocks.items()}, hidden, dropout).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=WEIGHT_DECAY)
    loss_fn = nn.MSELoss()
    n = len(parts["train"])
    history, best, best_state, waited = [], -1.0, None, 0
    for _ in range(MAX_EPOCHS):
        model.train()
        perm = torch.randperm(n, device=dev)
        for i in range(0, n, BATCH):
            idx = perm[i : i + BATCH]
            opt.zero_grad()
            loss = loss_fn(model({k: v[idx] for k, v in X["train"].items()}), y_train[idx])
            loss.backward()
            opt.step()
        val_srocc = evaluate(parts["val"]["ECR"], predict(model, X["val"]))["srocc"]
        history.append(val_srocc)
        # Early stopping on validation SROCC (our main metric), keeping the best weights seen.
        if val_srocc > best:
            best, waited = val_srocc, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            waited += 1
            if waited >= PATIENCE:
                break
    model.load_state_dict(best_state)
    return {
        "model": model,
        "X": X,
        "blocks": blocks,
        "stats": stats,
        "val_pred": predict(model, X["val"]),
        "best_epoch": int(np.argmax(history)) + 1,
        "epochs_run": len(history),
        "settings": {"hidden": hidden, "dropout": dropout, "lr": lr},
    }


def save(result: dict, path: Path = MODEL_OUT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": result["model"].state_dict(),
            "blocks": result["blocks"],
            "settings": result["settings"],
            "stats": {k: [a.tolist() for a in v] for k, v in result["stats"].items()},
        },
        path,
    )

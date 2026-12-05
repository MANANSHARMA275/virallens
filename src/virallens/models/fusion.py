"""A small PyTorch "fusion" model: one block per input type, joined, one output.

Used by models/final.py (Phase E row G), which runs it in its OWN process:
    python -m virallens.models.fusion <folder with train.parquet, val.parquet, job.json>
Why a separate process: on macOS, PyTorch and LightGBM each bring their own copy of OpenMP (the library
that runs work on several CPU cores). With both copies in one process, PyTorch's threads wait for each
other forever (seen 5 Dec: Phase E hung at row G with 0% CPU). So this module never imports LightGBM,
and final.py never imports this module.

    text (6 simple + text score + 384 MiniLM) ─┐
    handcrafted video+audio (19)  ─┤
    CLIP all + hook (1024)        ─┼─> each: Linear -> GELU -> Dropout (to 32 numbers)
    speech MiniLM (384) + flag    ─┘        joined (4 x 32) -> Linear -> GELU -> Linear -> sigmoid -> ECR

Why this shape: each input type has very different size and scale; giving each its own small block
lets the model squeeze each into the same 32 numbers before mixing them.
With ~3,000 training videos the model must stay small, so: dropout, weight decay, early stopping.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from virallens.features.tabular import FEATURES as TABULAR
from virallens.models.evaluate import evaluate

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
MODEL_OUT = ROOT / "models" / "fusion.pt"
SEED, HIDDEN, DROPOUT = 42, 32, 0.3
MAX_EPOCHS, PATIENCE, BATCH, LR, WEIGHT_DECAY = 300, 25, 128, 1e-3, 1e-2


def blocks_from(df: pd.DataFrame, handcrafted: list[str]) -> dict[str, list[str]]:
    return {
        # the text model's (out-of-fold) score carries TF-IDF's signal; MiniLM gives the meaning
        "text": TABULAR + ["text_score"] + [c for c in df.columns if c.startswith("txt_")],
        "handcrafted": handcrafted,  # passed in: the list lives in ablation.py, which imports LightGBM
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


def fit(
    parts: dict[str, pd.DataFrame],
    handcrafted: list[str],
    hidden: int = HIDDEN,
    dropout: float = DROPOUT,
    lr: float = LR,
) -> dict:
    """Train on parts["train"], early-stop on val SROCC. Returns the model, its inputs and val predictions."""
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = "cpu"  # small model, small data: CPU is fast enough and gives repeatable results
    blocks = blocks_from(parts["train"], handcrafted)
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


def run_grid(folder: Path) -> None:
    """Try each setting in job.json, keep the best on val SROCC, save it, write result.json."""
    job = json.loads((folder / "job.json").read_text())
    # test.parquet is only there for the final report (models/report_all.py): never used for choosing
    parts = {
        s: pd.read_parquet(folder / f"{s}.parquet")
        for s in ("train", "val", "test")
        if (folder / f"{s}.parquet").exists()
    }
    tried, best = [], None
    for g in job["grid"]:
        r = fit(parts, job["handcrafted"], **g)
        v = evaluate(parts["val"]["ECR"].to_numpy(), r["val_pred"])
        tried.append({**r["settings"], "val_srocc": v["srocc"], "best_epoch": r["best_epoch"]})
        print(f"G fusion {g} val SROCC {v['srocc']:.4f} (best epoch {r['best_epoch']})", flush=True)
        if best is None or v["srocc"] > best[1]:
            best = (r, v["srocc"])
    save(best[0])
    out = {"tried": tried, "settings": best[0]["settings"], "val_pred": best[0]["val_pred"].tolist()}
    if "test" in parts:
        out["test_pred"] = predict(best[0]["model"], best[0]["X"]["test"]).tolist()
    (folder / "result.json").write_text(json.dumps(out))


if __name__ == "__main__":
    assert "lightgbm" not in sys.modules, "LightGBM must not share a process with PyTorch (OpenMP clash)"
    run_grid(Path(sys.argv[1]))

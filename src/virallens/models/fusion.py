"""A small PyTorch "fusion" model: one block per input type, joined, one output.

Run (after ablation.py has written data/features/subset_matrix.parquet and the embeddings exist):
    uv run python -m virallens.models.fusion

    text  (6 simple + 384 MiniLM) ─┐
    handcrafted video+audio (19)  ─┤
    CLIP all + hook (1024)        ─┼─> each: Linear -> GELU -> Dropout (to 32 numbers)
    speech MiniLM (384) + flag    ─┘        joined (4 x 32) -> Linear -> GELU -> Linear -> sigmoid -> ECR

Why this shape: each input type has very different size and scale; giving each its own small block
lets the model squeeze each into the same 32 numbers before mixing them.
With ~3,000 training videos the model must stay small, so: dropout, weight decay, early stopping.
Writes results/fusion.json, results/fusion_curves.png, models/fusion.pt and
results/fusion_preds.parquet (val/test predictions by Id, for the final comparison).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402

from virallens.features.tabular import SERVING_FEATURES as TABULAR  # noqa: E402
from virallens.models.ablation import HANDCRAFTED, load_subset  # noqa: E402
from virallens.models.evaluate import evaluate, evaluate_with_ci, fmt  # noqa: E402
from virallens.models.tracking import log_experiment  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
MODEL_OUT = ROOT / "models" / "fusion.pt"
SEED, HIDDEN, DROPOUT = 42, 32, 0.3
MAX_EPOCHS, PATIENCE, BATCH, LR, WEIGHT_DECAY = 300, 25, 128, 1e-3, 1e-2


def blocks_from(df: pd.DataFrame) -> dict[str, list[str]]:
    return {
        "text": TABULAR + [c for c in df.columns if c.startswith("txt_")],
        "handcrafted": HANDCRAFTED,
        "clip": [c for c in df.columns if c.startswith("clip_all_") or c.startswith("clip_hook_")],
        "speech": [c for c in df.columns if c.startswith("asr_")] + ["has_speech"],
    }


class Fusion(nn.Module):
    def __init__(self, sizes: dict[str, int]):
        super().__init__()
        # One encoder per input type. LayerNorm first: puts each block on a similar scale.
        self.encoders = nn.ModuleDict({
            name: nn.Sequential(nn.LayerNorm(d), nn.Linear(d, HIDDEN), nn.GELU(), nn.Dropout(DROPOUT))
            for name, d in sizes.items()
        })
        self.head = nn.Sequential(nn.Linear(HIDDEN * len(sizes), HIDDEN), nn.GELU(), nn.Dropout(DROPOUT),
                                  nn.Linear(HIDDEN, 1))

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


def main() -> None:
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    df = load_subset()
    blocks = blocks_from(df)
    parts = {s: df[df["split"] == s].reset_index(drop=True) for s in ("train", "val", "test")}
    stats = {}
    for name, cols in blocks.items():
        x = parts["train"][cols].to_numpy(np.float32)
        stats[name] = (np.nanmean(x, axis=0), np.nanstd(x, axis=0) + 1e-6)
    X = {s: tensors(p, blocks, stats, dev) for s, p in parts.items()}
    y = {s: torch.tensor(p["ECR"].to_numpy(np.float32), device=dev) for s, p in parts.items()}

    model = Fusion({k: len(v) for k, v in blocks.items()}).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    loss_fn = nn.MSELoss()
    n = len(parts["train"])
    history, best, best_state, waited = [], -1.0, None, 0
    start = time.time()
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        perm = torch.randperm(n, device=dev)
        total = 0.0
        for i in range(0, n, BATCH):
            idx = perm[i:i + BATCH]
            opt.zero_grad()
            loss = loss_fn(model({k: v[idx] for k, v in X["train"].items()}), y["train"][idx])
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        val_pred = predict(model, X["val"])
        val_loss = float(np.mean((val_pred - parts["val"]["ECR"].to_numpy()) ** 2))
        val_srocc = evaluate(parts["val"]["ECR"], val_pred)["srocc"]
        history.append({"epoch": epoch, "train_mse": total / n, "val_mse": val_loss, "val_srocc": val_srocc})
        # Early stopping on validation SROCC (our main metric), keeping the best weights seen.
        if val_srocc > best:
            best, waited = val_srocc, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            waited += 1
            if waited >= PATIENCE:
                break
    model.load_state_dict(best_state)
    best_epoch = max(history, key=lambda h: h["val_srocc"])["epoch"]

    val_pred, test_pred = predict(model, X["val"]), predict(model, X["test"])
    val = evaluate(parts["val"]["ECR"], val_pred)
    test = evaluate_with_ci(parts["test"]["ECR"], test_pred)
    # Saved by Id so final.py can average fusion with LightGBM video by video.
    pd.concat([parts["val"][["Id", "split"]].assign(pred=val_pred),
               parts["test"][["Id", "split"]].assign(pred=test_pred)]).to_parquet(RESULTS / "fusion_preds.parquet",
                                                                                 index=False)
    print(f"fusion: best epoch {best_epoch}/{len(history)} ({time.time() - start:.0f}s on {dev}) | "
          f"val SROCC {val['srocc']:.3f} | test SROCC {fmt(test)} | PLCC {fmt(test, 'plcc')} | MAE {test['mae']:.3f}")

    h = pd.DataFrame(history)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    axes[0].plot(h["epoch"], h["train_mse"], color="#257de0", linewidth=2, label="train")
    axes[0].plot(h["epoch"], h["val_mse"], color="#f47230", linewidth=2, label="validation")
    axes[0].set_title("Loss (mean squared error)", fontsize=10, fontweight="bold")
    axes[0].legend(frameon=False)
    axes[1].plot(h["epoch"], h["val_srocc"], color="#f47230", linewidth=2)
    axes[1].axvline(best_epoch, color="#9c9c9c", linestyle="--", linewidth=1)
    axes[1].text(best_epoch, h["val_srocc"].min(), f" best epoch {best_epoch}", color="#666666", fontsize=8)
    axes[1].set_title("Validation SROCC", fontsize=10, fontweight="bold")
    for ax in axes:
        ax.set_xlabel("epoch")
        ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    fig.savefig(RESULTS / "fusion_curves.png", dpi=130)
    plt.close(fig)

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": best_state, "blocks": blocks, "stats": {k: [a.tolist() for a in v] for k, v in stats.items()}},
               MODEL_OUT)
    (RESULTS / "fusion.json").write_text(json.dumps({"val": val, "test": test, "best_epoch": best_epoch,
                                                     "epochs_run": len(history), "history": history}, indent=2))
    log_experiment(name="subset fusion (PyTorch)", model="fusion MLP", feature_group="all (raw embeddings)",
                   val=val, test=test, takeaway=f"Best at epoch {best_epoch}; early-stopped on val SROCC.",
                   params={"hidden": HIDDEN, "dropout": DROPOUT, "lr": LR, "weight_decay": WEIGHT_DECAY,
                           "best_epoch": best_epoch}, experiment="virallens-subset")


if __name__ == "__main__":
    main()

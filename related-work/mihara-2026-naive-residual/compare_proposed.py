"""Paired per-series comparison with the 2-Exp-52 models, reloaded from their checkpoints (no retraining).

    # PYTHONPATH must point at the code that wrote the checkpoints (the model changed since 2-Exp-52)
    PYTHONPATH=<2-Exp-52 worktree>/src python related-work/mihara-2026-naive-residual/compare_proposed.py \
        --runs <2-Exp-52 run directory> --results related-work/mihara-2026-naive-residual/results
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from decoupled_ts.residual_experiments import (future_holdout_metrics, make_residual_model, predict_residuals)
from decoupled_ts.retail_data import build_retail_data
from decoupled_ts.train import make_loader

parser = argparse.ArgumentParser()
parser.add_argument("--runs", required=True)
parser.add_argument("--results", required=True)
args = parser.parse_args()
here = Path(__file__).resolve().parent
config = json.loads((here / "../../configs/2-Exp-52_unified_future_horizon_freshretailnet.json").read_text())
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
bundle = build_retail_data(config)
config["train"]["num_workers"] = 0  # no __main__ guard here
loader = make_loader(bundle.test, config, shuffle=False)
mine = np.load(Path(args.results) / "per_series_mae.npz")
rng = np.random.default_rng(0)
report = {}
for variant in config["experiments"]:
    if variant["name"] == "empirical_anova_main_effects":
        continue
    errors, maes = [], []
    for seed in config["sweep"]["seeds"]:
        model = make_residual_model(config, variant, bundle.input_dim, bundle.days, bundle.hours).to(device)
        path = Path(args.runs) / "horizon7" / f"seed_{seed}" / variant["name"] / "best.pt"
        state = torch.load(path, map_location=device, weights_only=False)
        model.load_state_dict(state.get("model", state.get("model_state", state)))
        arrays = predict_residuals(model, loader, config, device)
        maes.append(future_holdout_metrics(arrays)["future_corrected_cell_mae"])
        region = (arrays["future_cells"] > 0) & (arrays["observed"] > 0)
        err = np.abs(arrays["baseline"] + arrays["residual_hat"] - arrays["sales"]) * region
        errors.append(err.sum(axis=(1, 2)) / np.clip(region.sum(axis=(1, 2)), 1, None))
    ours = np.mean(errors, axis=0)
    entry = {"future_mae_mean": float(np.mean(maes)), "future_mae_sd": float(np.std(maes, ddof=1)), "paired": {}}
    idx = rng.integers(0, len(ours), size=(2000, len(ours)))
    for name in ("daily7", "dlinear__plain", "dlinear__daily7__b+pen", "meaninit__dlinear__plain", "patchtst__daily7__b+pen"):
        diff = mine[name] - ours
        means = diff[idx].mean(axis=1)
        entry["paired"][f"{name} - {variant['name']}"] = [
            float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]
    report[variant["name"]] = entry
(Path(args.results) / "compare_proposed.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))

"""Run Mihara (2026) in this repository's 2-Exp-52 future-horizon scenario.

    PYTHONPATH=src python related-work/mihara-2026-naive-residual/run_reproduction.py \
        --config related-work/mihara-2026-naive-residual/config.json \
        --out related-work/mihara-2026-naive-residual/results
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mihara import Combined, DLinear, PatchTST, fill_stockouts, naive_forecast, series_mae, training_loss  # noqa: E402

from decoupled_ts.retail_models import flatten_to_grid  # noqa: E402
from decoupled_ts.residual_experiments import future_holdout_metrics, residual_batch  # noqa: E402
from decoupled_ts.retail_data import build_retail_data  # noqa: E402

NAIVES = {"daily7": (1, 7), "weekly3": (7, 3)}  # (period in days, number of cycles)


def collect(dataset, config: dict, device) -> dict[str, torch.Tensor]:
    keys = ("sales", "observed", "baseline", "residual", "future_cells", "grid")
    chunks: dict[str, list[torch.Tensor]] = {k: [] for k in keys}
    for batch in DataLoader(dataset, batch_size=256, shuffle=False):
        rb = residual_batch(batch, config)
        rb["grid"] = flatten_to_grid(batch["x"])
        for key in keys:
            chunks[key].append(rb[key])
    full = {k: torch.cat(v).float() for k, v in chunks.items()}
    horizon = int(config["residual"]["future_mask_days"])
    visible = full["sales"].shape[1] - horizon
    history_sales, history_observed = full["sales"][:, :visible], full["observed"][:, :visible]
    data = {
        "history": fill_stockouts(history_sales, history_observed),
        "target": full["sales"][:, visible:],
        "observed": full["observed"][:, visible:],
        "covariates": full["grid"][:, visible:, :, 2:],  # drop sales and stock status
    }
    for name, (period, cycles) in NAIVES.items():
        data[f"naive_{name}"] = naive_forecast(history_sales, history_observed, period, cycles, horizon)
    data = {k: v.to(device) for k, v in data.items()}
    data["_full"] = {k: v.numpy() for k, v in full.items() if k != "grid"}
    return data


def evaluate(data: dict, forecast: torch.Tensor) -> tuple[dict[str, float], np.ndarray]:
    full = dict(data["_full"])
    horizon = forecast.shape[1]
    yhat = full["baseline"].copy()
    yhat[:, -horizon:] = forecast.cpu().numpy()
    full["residual_hat"] = yhat - full["baseline"]
    m = future_holdout_metrics(full)
    out = {k: m[k] for k in ("future_baseline_cell_mae", "future_corrected_cell_mae", "future_corrected_cell_bias",
                             "future_residual_hour_profile_corr")}
    out["future_improvement"] = 1.0 - out["future_corrected_cell_mae"] / out["future_baseline_cell_mae"]
    per_series = series_mae(forecast, data["target"], data["observed"]).cpu().numpy()
    valid = (data["observed"].sum(dim=(1, 2)) > 0).cpu().numpy()
    # the paper's improvement rate: per-series 1 - e_model / e_naive, averaged with equal weights
    for name in NAIVES:
        e_naive = series_mae(data[f"naive_{name}"], data["target"], data["observed"]).cpu().numpy()
        keep = valid & (e_naive > 1e-8)
        rate = 1.0 - per_series[keep] / e_naive[keep]
        out[f"rate_vs_{name}_mean"] = float(rate.mean())
        out[f"rate_vs_{name}_median"] = float(np.median(rate))
    return out, per_series


def make_model(config: dict, spec: dict, length: int, horizon_cells: int, cov_dim: int) -> Combined:
    if spec["backbone"] == "dlinear":
        backbone = DLinear(length, horizon_cells, **config["dlinear"])
    else:
        backbone = PatchTST(length, horizon_cells, **config["patchtst"])
    return Combined(backbone, spec["mode"], cov_dim if spec["covariates"] else 0, config["covariate_hidden"])


def run_one(config: dict, spec: dict, seed: int, train: dict, valid: dict, test: dict):
    torch.manual_seed(seed)
    tc = config["train"]
    device = train["target"].device
    length = train["history"].shape[1] * train["history"].shape[2]
    cells = train["target"].shape[1] * train["target"].shape[2]
    model = make_model(config, spec, length, cells, train["covariates"].shape[-1]).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=tc["weight_decay"])
    naive_key = f"naive_{spec['naive']}"
    generator = torch.Generator().manual_seed(seed)

    def forward(data, idx=slice(None)):
        return model(data["history"][idx], data[naive_key][idx], data["covariates"][idx])

    best, best_state, best_epoch, stale = float("inf"), None, 0, 0
    for epoch in range(1, tc["epochs"] + 1):
        model.train()
        for idx in torch.randperm(len(train["target"]), generator=generator).split(tc["batch_size"]):
            idx = idx.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = training_loss(forward(train, idx), train[naive_key][idx], train["target"][idx],
                                 train["observed"][idx], spec["alpha"])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), tc["grad_clip"])
            optimizer.step()
        model.eval()
        with torch.no_grad():
            # cell-level MAE without the penalty, so that selection is the same for every variant
            pred = torch.cat([forward(valid, i) for i in torch.arange(len(valid["target"]), device=device).split(256)])
            score = float(((pred - valid["target"]).abs() * valid["observed"]).sum() / valid["observed"].sum())
        if score < best:
            best, best_state, best_epoch, stale = score, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            stale += 1
            if stale >= tc["patience"]:
                break
    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pred = torch.cat([forward(test, i) for i in torch.arange(len(test["target"]), device=device).split(256)])
    metrics, per_series = evaluate(test, pred)
    metrics.update({"valid_mae": best, "best_epoch": best_epoch, "epochs_run": epoch})
    if model.w_logit is not None:
        metrics["w"] = float(torch.sigmoid(model.w_logit.detach()))
    return metrics, per_series


def variant_specs(config: dict) -> list[dict]:
    specs = []
    for backbone, covariates in (("dlinear", False), ("patchtst", False), ("dlinear", True)):
        label = backbone + ("_cov" if covariates else "")
        base = {"backbone": backbone, "covariates": covariates}
        specs.append({**base, "name": f"{label}/plain", "mode": "plain", "naive": "daily7", "alpha": 0.0})
        for naive in NAIVES:
            for mode, tag in (("add", "a"), ("weighted", "b")):
                for alpha, dagger in ((0.0, ""), (config["penalty_alpha"], "+pen")):
                    specs.append({**base, "name": f"{label}/{naive}/{tag}{dagger}", "mode": mode,
                                  "naive": naive, "alpha": alpha})
        # penalty on a model without the naive combination, to separate the two ingredients
        for naive in NAIVES:
            specs.append({**base, "name": f"{label}/{naive}/plain+pen", "mode": "plain", "naive": naive,
                          "alpha": config["penalty_alpha"]})
    return specs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seeds", type=int, nargs="*")
    parser.add_argument("--epochs", type=int, help="debug: override the epoch budget")
    parser.add_argument("--only", help="debug: run only variants whose name contains this string")
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text())
    if args.epochs:
        config["train"]["epochs"] = args.epochs
    seeds = args.seeds or config["seeds"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(config["seed"])
    bundle = build_retail_data(config)
    train, valid, test = (collect(getattr(bundle, s), config, device) for s in ("train", "valid", "test"))
    # standardise covariates with training statistics (raw weather columns are on very different scales)
    mean = train["covariates"].mean(dim=(0, 1, 2))
    std = train["covariates"].std(dim=(0, 1, 2)).clamp_min(1e-6)
    for data in (train, valid, test):
        data["covariates"] = (data["covariates"] - mean) / std
    print(f"covariate_channels={train['covariates'].shape[-1]}", flush=True)
    print(f"device={device} train={len(train['target'])} valid={len(valid['target'])} test={len(test['target'])}", flush=True)

    naive_results = {}
    per_series: dict[str, np.ndarray] = {}
    series_baseline = torch.from_numpy(test["_full"]["baseline"][:, -test["target"].shape[1]:]).to(device)
    for name, forecast in {"series_mean": series_baseline, **{n: test[f"naive_{n}"] for n in NAIVES}}.items():
        naive_results[name], per_series[name] = evaluate(test, forecast)
        print(f"{name:<32} future MAE {naive_results[name]['future_corrected_cell_mae']:.5f}", flush=True)

    specs = [s for s in variant_specs(config) if not args.only or args.only in s["name"]]
    runs = []

    def execute(spec):
        start = time.time()
        stack = []
        for seed in seeds:
            metrics, series_error = run_one(config, spec, seed, train, valid, test)
            runs.append({**spec, "seed": seed, **metrics})
            stack.append(series_error)
        per_series[spec["name"]] = np.mean(stack, axis=0)
        mae = [r["future_corrected_cell_mae"] for r in runs if r["name"] == spec["name"]]
        print(f"{spec['name']:<32} future MAE {np.mean(mae):.5f} +- {np.std(mae):.5f} ({time.time() - start:.0f}s)", flush=True)
        (out / "results_runs.json").write_text(json.dumps({"naive": naive_results, "runs": runs}, indent=1))

    for spec in specs:
        execute(spec)

    # alpha is not given in the paper: check how much the penalised variants depend on it
    for alpha in config["alpha_sensitivity"]:
        for spec in specs:
            if spec["alpha"] > 0 and spec["mode"] == "weighted" and not spec["covariates"]:
                execute({**spec, "alpha": alpha, "name": f"{spec['name']}@alpha{alpha}"})

    np.savez_compressed(out / "per_series_mae.npz", **{k.replace("/", "__"): v for k, v in per_series.items()})


if __name__ == "__main__":
    main()

"""Run the Jimenez-Varon et al. (2024) HDFTS point forecast in this repository's scenario.

Scenario = the 2-Exp-52 future-horizon condition: FreshRetailNet-50K, 28-day x 24-hour
window per store-product series, the last 7 days hidden (sales/stock channels),
`series_mean` baseline, MAE on the hidden days over observed (non stock-out) cells.
Data loading, the baseline, the hidden-cell mask and `future_holdout_metrics` are the
repository's own, so the numbers are directly comparable with doc/2-Exp-52.

    PYTHONPATH=src python related-work/jimenez-varon-2024-hdfts/run_reproduction.py \
        --config related-work/jimenez-varon-2024-hdfts/config.json \
        --out related-work/jimenez-varon-2024-hdfts/results
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hdfts import HdftsConfig, hdfts_forecast  # noqa: E402

from decoupled_ts.residual_experiments import future_holdout_metrics, residual_batch  # noqa: E402
from decoupled_ts.retail_data import build_retail_data  # noqa: E402


def collect_arrays(config: dict, split: str) -> dict[str, np.ndarray]:
    bundle = build_retail_data(config)
    dataset = getattr(bundle, split)
    loader = DataLoader(dataset, batch_size=256, shuffle=False, num_workers=0)
    keys = ("sales", "observed", "baseline", "residual", "future_cells")
    chunks: dict[str, list[np.ndarray]] = {k: [] for k in keys}
    for batch in loader:
        rb = residual_batch(batch, config)
        for key in keys:
            chunks[key].append(rb[key].cpu().numpy())
    return {k: np.concatenate(v, axis=0) for k, v in chunks.items()}


def per_series_future_mae(arrays: dict[str, np.ndarray], yhat: np.ndarray) -> np.ndarray:
    region = (arrays["future_cells"] > 0) & (arrays["observed"] > 0)
    err = np.abs(yhat - arrays["sales"]) * region
    return err.sum(axis=(1, 2)) / np.clip(region.sum(axis=(1, 2)), 1, None)


def evaluate(arrays: dict[str, np.ndarray], yhat: np.ndarray) -> dict[str, float]:
    ev = dict(arrays)
    ev["residual_hat"] = yhat - arrays["baseline"]
    metrics = future_holdout_metrics(ev)
    base = metrics["future_baseline_cell_mae"]
    metrics["future_improvement"] = 1.0 - metrics["future_corrected_cell_mae"] / base
    return metrics


def paired_bootstrap(diff: np.ndarray, n: int, seed: int) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diff), size=(n, len(diff)))
    means = diff[idx].mean(axis=1)
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--split", default="test", choices=["test", "valid"])
    parser.add_argument("--max-series", type=int, default=0, help="debug: use only the first N series")
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    arrays = collect_arrays(config, args.split)
    if args.max_series > 0:
        arrays = {k: v[: args.max_series] for k, v in arrays.items()}
    n_series, n_days, n_hours = arrays["sales"].shape
    n_future = int(arrays["future_cells"][0, :, 0].sum())
    n_visible = n_days - n_future
    print(f"split={args.split} series={n_series} days={n_days} hours={n_hours} visible={n_visible} future={n_future}")

    # (S, G=1, T, U) with NaN for stock-out / hidden cells; only the visible days are ever used
    y = np.where(arrays["observed"] > 0, arrays["sales"], np.nan).astype(np.float64)[:, None]
    y[:, :, n_visible:, :] = np.nan

    results: list[dict] = []
    per_series: dict[str, np.ndarray] = {}
    fcfg = config.get("fpca", {})
    for variant in config["variants"]:
        cfg = HdftsConfig(
            anova=variant["anova"],
            score_model=variant["score_model"],
            k_fixed=variant.get("k_fixed"),
            tau=float(fcfg.get("tau", 1e-3)),
            kmax=int(fcfg.get("kmax", 10)),
            max_p=int(fcfg.get("max_p", 2)),
        )
        start = time.time()
        out = hdfts_forecast(y, n_visible, cfg)
        yhat = out["yhat"][:, 0]
        metrics = evaluate(arrays, yhat)
        metrics.update(
            {
                "variant": variant["name"],
                "mean_k": float(out["k"].mean()),
                "k_hist": {int(k): int((out["k"] == k).sum()) for k in np.unique(out["k"])},
                "seconds": round(time.time() - start, 1),
            }
        )
        per_series[variant["name"]] = per_series_future_mae(arrays, yhat)
        results.append(metrics)
        print(
            f"{variant['name']:<22} future MAE {metrics['future_corrected_cell_mae']:.5f}  "
            f"impr {100 * metrics['future_improvement']:.2f}%  bias {metrics['future_corrected_cell_bias']:+.4f}  "
            f"hour-corr {metrics.get('future_residual_hour_profile_corr', float('nan')):.4f}  "
            f"meanK {metrics['mean_k']:.2f}  ({metrics['seconds']}s)"
        )

    ref = config["variants"][0]["name"]
    boot = config.get("bootstrap", {"n": 2000, "seed": 0})
    for row in results:
        diff = per_series[row["variant"]] - per_series[ref]
        mean, lo, hi = paired_bootstrap(diff, int(boot["n"]), int(boot["seed"]))
        row["paired_vs_ref"] = {"ref": ref, "mean_mae_diff": mean, "ci95": [lo, hi]}

    summary = {
        "split": args.split,
        "n_series": n_series,
        "n_visible_days": n_visible,
        "n_future_days": n_future,
        "baseline_future_mae": results[0]["future_baseline_cell_mae"],
        "results": results,
    }
    name = f"results_{args.split}" + (f"_first{args.max_series}" if args.max_series else "")
    (out_dir / f"{name}.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {out_dir / (name + '.json')}")


if __name__ == "__main__":
    main()

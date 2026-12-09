"""Run the 2-Exp-52 comparison with a fixed integral penalty."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from decoupled_ts.component_analysis import component_constraint_metrics
from decoupled_ts.residual_experiments import COMPONENT_KEYS, cancellation_ratio
from decoupled_ts.residual_sweeps import run_residual_sweep

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def summarize(sweep_dir: Path, output: Path) -> None:
    sweep = json.loads((sweep_dir / "summary.json").read_text())
    config = json.loads((sweep_dir / "base_config.json").read_text())
    horizon = config["residual"]["future_mask_days"]
    rows = []
    for row in sweep["results"]:
        run_dir = sweep_dir / row["scenario"] / f"seed_{row['seed']}" / row["name"]
        arrays = {key: np.load(run_dir / f"{key}.npy") for key in (*COMPONENT_KEYS, "observed")}
        rows.append({
            "seed": row["seed"],
            "condition": row["name"],
            "best_epoch": row["best_epoch"],
            "stopped_epoch": row["stopped_epoch"],
            "valid_reconstruction_mae": row["best_validation_score"],
            "future_mae": row["future_corrected_cell_mae"],
            "future_baseline_mae": row["future_baseline_cell_mae"],
            **component_constraint_metrics(arrays),
            "cancellation_ratio": cancellation_ratio(arrays)["ratio"],
            "future_cancellation_ratio": cancellation_ratio({
                key: array[:, -horizon:] for key, array in arrays.items()
            })["ratio"],
        })
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/freshretailnet")
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    if not args.summarize_only:
        spec = json.loads((HERE / "config.json").read_text())
        config = json.loads((ROOT / spec["source_config"]).read_text())
        config["dataset"].update(data_dir=str(args.data_dir), cache_dir=str(args.data_dir / "cache"))
        config["train"].update(num_workers=0, device="cuda")
        config["output"]["save_hour_heatmap"] = False
        config["sweep"]["output_dir"] = str(args.runs)
        config["experiments"] = spec["experiments"]
        args.runs.mkdir(parents=True, exist_ok=True)
        config_path = args.runs / "launch_config.json"
        config_path.write_text(json.dumps(config, indent=2) + "\n")
        run_residual_sweep(str(config_path))

    summarize(args.runs, args.out)


if __name__ == "__main__":
    main()

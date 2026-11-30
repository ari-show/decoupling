"""2-Exp-58: paired comparison of calendar vs window-index weekday features.

Reads the two residual sweeps and reports, per variant, the mean +- SD of the
main metrics for each weekday source and the seed-level paired difference
(calendar - window_index). Writes ``figures/2-Exp-58/paired.json`` and prints
Markdown tables for the design doc.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

RUNS = {
    "in_window": Path("runs/2-Exp-58_calendar_weekday_freshretailnet/all_results.csv"),
    "future": Path("runs/2-Exp-58_calendar_weekday_future_freshretailnet/all_results.csv"),
}
METRICS = {
    "in_window": [
        "corrected_cell_mae",
        "corrected_cell_wape",
        "high_residual_top10_corrected_mae",
        "corrected_cell_bias",
        "calibrated_corrected_cell_mae",
        "best_epoch",
        "stopped_epoch",
    ],
    "future": [
        "future_corrected_cell_mae",
        "future_corrected_cell_bias",
        "context_corrected_cell_mae",
        "corrected_cell_mae",
        "best_epoch",
        "stopped_epoch",
    ],
}
PRIMARY = {"in_window": "corrected_cell_mae", "future": "future_corrected_cell_mae"}
SCENARIOS = ("window_index", "calendar")


def _load(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _value(row: dict[str, str], metric: str) -> float:
    raw = row.get(metric, "")
    return float(raw) if raw not in ("", None) else float("nan")


def analyze(setting: str, rows: list[dict[str, str]]) -> dict:
    variants = list(dict.fromkeys(r["name"] for r in rows))
    out: dict = {}
    for variant in variants:
        by = {s: {int(r["seed"]): r for r in rows if r["name"] == variant and r["scenario"] == s} for s in SCENARIOS}
        seeds = sorted(set(by["window_index"]) & set(by["calendar"]))
        entry: dict = {"seeds": seeds, "metrics": {}}
        for metric in METRICS[setting]:
            w = np.array([_value(by["window_index"][s], metric) for s in seeds])
            c = np.array([_value(by["calendar"][s], metric) for s in seeds])
            if np.all(np.isnan(w)) and np.all(np.isnan(c)):
                continue
            d = c - w
            entry["metrics"][metric] = {
                "window_index_mean": float(np.nanmean(w)),
                "window_index_sd": float(np.nanstd(w, ddof=1)) if len(seeds) > 1 else 0.0,
                "calendar_mean": float(np.nanmean(c)),
                "calendar_sd": float(np.nanstd(c, ddof=1)) if len(seeds) > 1 else 0.0,
                "diff_mean": float(np.nanmean(d)),
                "diff_sd": float(np.nanstd(d, ddof=1)) if len(seeds) > 1 else 0.0,
                "diff_max_abs": float(np.nanmax(np.abs(d))),
                "calendar_lower_count": int(np.sum(d < 0)),
                "per_seed_diff": [float(x) for x in d],
            }
        out[variant] = entry
    return out


def _fmt(x: float) -> str:
    return f"{x:.5f}" if abs(x) >= 1e-4 or x == 0 else f"{x:.2e}"


def print_tables(setting: str, result: dict) -> None:
    primary = PRIMARY[setting]
    print(f"\n### {setting}: {primary}\n")
    print("| variant | window_index | calendar | 差（cal − win） | calendar が小さい seed |")
    print("|---|---:|---:|---:|---:|")
    for variant, entry in result.items():
        m = entry["metrics"].get(primary)
        if m is None:
            continue
        print(
            f"| `{variant}` | {_fmt(m['window_index_mean'])} ± {_fmt(m['window_index_sd'])} "
            f"| {_fmt(m['calendar_mean'])} ± {_fmt(m['calendar_sd'])} "
            f"| {_fmt(m['diff_mean'])} ± {_fmt(m['diff_sd'])} | {m['calendar_lower_count']}/{len(entry['seeds'])} |"
        )
    print(f"\n#### {setting}: 補助指標（diff mean ± SD）\n")
    for variant, entry in result.items():
        parts = [
            f"{k}={_fmt(v['diff_mean'])}±{_fmt(v['diff_sd'])}"
            for k, v in entry["metrics"].items()
            if k != primary
        ]
        print(f"- `{variant}`: " + ", ".join(parts))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="figures/2-Exp-58/paired.json")
    args = parser.parse_args()
    results = {}
    for setting, path in RUNS.items():
        if not path.exists():
            print(f"skip {setting}: {path} not found")
            continue
        results[setting] = analyze(setting, _load(path))
        print_tables(setting, results[setting])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()

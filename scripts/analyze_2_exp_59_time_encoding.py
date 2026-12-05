"""2-Exp-59: time encoding (none / integer / sincos) x day encoder (mlp / gru).

Reads the two residual sweeps, checks the sanity / reproducibility conditions,
computes the pre-registered seed-paired contrasts and their verdicts, copies the
raw CSVs to ``figures/2-Exp-59/`` and prints Markdown tables for the design doc.

Verdict rule (pre-registered): with paired mean difference d and reference-cell
seed SD s, "effect" if >= 4/5 seeds share the sign and |d| > s; "none" if
|d| <= s and at most 3/5 seeds share the sign; otherwise "undecided".
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path

import numpy as np

RUNS = {
    "in_window": Path("runs/2-Exp-59_time_encoding_freshretailnet/all_results.csv"),
    "future": Path("runs/2-Exp-59_time_encoding_future_freshretailnet/all_results.csv"),
}
REFERENCE_RUNS = {
    "in_window": Path("runs/2-Exp-58_calendar_weekday_freshretailnet/all_results.csv"),
    "future": Path("runs/2-Exp-58_calendar_weekday_future_freshretailnet/all_results.csv"),
}
PRIMARY = {"in_window": "corrected_cell_mae", "future": "future_corrected_cell_mae"}
AUX = {
    "in_window": [
        "corrected_cell_wape",
        "high_residual_top10_corrected_mae",
        "corrected_cell_bias",
        "hour_component_residual_profile_corr",
        "diag_day_relative_amplitude",
        "diag_hour_relative_amplitude",
        "best_epoch",
        "stopped_epoch",
    ],
    "future": [
        "context_corrected_cell_mae",
        "future_corrected_cell_bias",
        "corrected_cell_mae",
        "diag_day_relative_amplitude",
        "best_epoch",
        "stopped_epoch",
    ],
}
ENCODINGS = ("none", "integer", "sincos")
ARCHS = {"mlp": "centered_day_mlp", "gru": "centered_day_gru"}
ANOVA = "empirical_anova_main_effects"
SEEDS = (17, 23, 31, 47, 59)
N_BOOT = 10_000


def _load(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(raw: str | None) -> float:
    try:
        return float(raw) if raw not in ("", None) else float("nan")
    except ValueError:
        return float("nan")


def _cell(rows, scenario: str, name: str, metric: str) -> np.ndarray:
    by_seed = {int(r["seed"]): r for r in rows if r.get("scenario") == scenario and r["name"] == name}
    return np.array([_num(by_seed[s].get(metric)) for s in SEEDS])


def _sd(x: np.ndarray) -> float:
    return float(np.std(x, ddof=1))


def _boot_ci(d: np.ndarray, seed: int = 0) -> list[float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(N_BOOT, len(d)))
    means = d[idx].mean(axis=1)
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def _verdict(d: np.ndarray, s: float) -> str:
    mean = float(d.mean())
    agree = max(int(np.sum(d > 0)), int(np.sum(d < 0)))
    if agree >= 4 and abs(mean) > s:
        return "effect"
    if abs(mean) <= s and agree <= 3:
        return "none"
    return "undecided"


def _contrast(d: np.ndarray, ref: np.ndarray) -> dict:
    s = _sd(ref)
    return {
        "diff_mean": float(d.mean()),
        "diff_sd": _sd(d),
        "ref_sd": s,
        "positive_seeds": int(np.sum(d > 0)),
        "negative_seeds": int(np.sum(d < 0)),
        "boot_ci95": _boot_ci(d),
        "per_seed": [float(x) for x in d],
        "verdict": _verdict(d, s),
    }


def analyze(setting: str, rows: list[dict[str, str]]) -> dict:
    metric = PRIMARY[setting]
    out: dict = {"metric": metric, "cells": {}, "contrasts": {}, "aux": {}}

    # Sanity: empirical ANOVA identical across encodings on every numeric metric.
    numeric = sorted({k for r in rows for k, v in r.items() if k not in {"scenario", "name", "seed"} and not np.isnan(_num(v))})
    anova_max = 0.0
    for key in numeric:
        if key == "train_seconds":
            continue
        base = _cell(rows, "sincos", ANOVA, key)
        for enc in ENCODINGS:
            other = _cell(rows, enc, ANOVA, key)
            both = ~(np.isnan(base) & np.isnan(other))
            if both.any():
                anova_max = max(anova_max, float(np.nanmax(np.abs(other[both] - base[both]))))
    out["sanity_anova_max_abs_diff"] = anova_max

    cells = {}
    for enc in ENCODINGS:
        for arch, name in ARCHS.items():
            v = _cell(rows, enc, name, metric)
            cells[(enc, arch)] = v
            out["cells"][f"{enc}/{arch}"] = {"mean": float(v.mean()), "sd": _sd(v), "per_seed": [float(x) for x in v]}
    anova = _cell(rows, "sincos", ANOVA, metric)
    out["cells"]["anova"] = {"mean": float(anova.mean()), "sd": _sd(anova)}

    for arch in ARCHS:
        ref = cells[("sincos", arch)]
        for enc in ("none", "integer"):
            out["contrasts"][f"{enc}-sincos/{arch}"] = _contrast(cells[(enc, arch)] - ref, ref)
    for enc in ENCODINGS:
        out["contrasts"][f"gru-mlp/{enc}"] = _contrast(cells[(enc, "gru")] - cells[(enc, "mlp")], cells[(enc, "mlp")])
    inter = (cells[("none", "mlp")] - cells[("sincos", "mlp")]) - (cells[("none", "gru")] - cells[("sincos", "gru")])
    out["contrasts"]["interaction(none-sincos)_mlp-gru"] = _contrast(inter, cells[("sincos", "mlp")])

    for key in AUX[setting]:
        out["aux"][key] = {}
        for enc in ENCODINGS:
            for arch, name in ARCHS.items():
                v = _cell(rows, enc, name, key)
                out["aux"][key][f"{enc}/{arch}"] = {"mean": float(np.nanmean(v)), "sd": float(np.nanstd(v, ddof=1))}
    return out


def reproduce(setting: str, rows: list[dict[str, str]]) -> dict:
    ref_path = REFERENCE_RUNS[setting]
    if not ref_path.exists():
        return {"available": False}
    ref_rows = _load(ref_path)
    result = {"available": True}
    for metric in (PRIMARY[setting], "corrected_cell_mae", "best_epoch", "stopped_epoch"):
        ours = _cell(rows, "sincos", ARCHS["gru"], metric)
        theirs = _cell(ref_rows, "calendar", "output_decomp_centered", metric)
        result[metric] = {"max_abs_diff": float(np.max(np.abs(ours - theirs))), "ours": ours.tolist(), "2-Exp-58": theirs.tolist()}
    return result


def _f(x: float) -> str:
    return f"{x:+.5f}" if x != 0 else "0"


def print_tables(setting: str, res: dict) -> None:
    print(f"\n### {setting}: {res['metric']}\n")
    print(f"sanity anova max |diff| = {res['sanity_anova_max_abs_diff']:.3g}")
    print(f"empirical ANOVA = {res['cells']['anova']['mean']:.5f}\n")
    print("| 時刻表現 | `centered_day_mlp` | `centered_day_gru` |")
    print("|---|---:|---:|")
    for enc in ENCODINGS:
        m, g = res["cells"][f"{enc}/mlp"], res["cells"][f"{enc}/gru"]
        print(f"| `{enc}` | {m['mean']:.5f} ± {m['sd']:.5f} | {g['mean']:.5f} ± {g['sd']:.5f} |")
    print("\n| 対比 | 平均差 ± SD | 基準 SD | 正/負 seed | bootstrap 95% CI | 判定 |")
    print("|---|---:|---:|---:|---:|---|")
    for key, c in res["contrasts"].items():
        lo, hi = c["boot_ci95"]
        print(
            f"| `{key}` | {_f(c['diff_mean'])} ± {c['diff_sd']:.5f} | {c['ref_sd']:.5f} "
            f"| {c['positive_seeds']}/{c['negative_seeds']} | [{_f(lo)}, {_f(hi)}] | {c['verdict']} |"
        )
    print("\nper-seed diffs:")
    for key, c in res["contrasts"].items():
        print(f"- {key}: " + " / ".join(_f(x) for x in c["per_seed"]))
    print("\naux (mean ± sd):")
    for key, cells in res["aux"].items():
        print(f"- {key}: " + ", ".join(f"{k}={v['mean']:.4f}±{v['sd']:.4f}" for k, v in cells.items()))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="figures/2-Exp-59")
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for setting, path in RUNS.items():
        if not path.exists():
            print(f"skip {setting}: {path} not found")
            continue
        rows = _load(path)
        shutil.copyfile(path, out_dir / f"all_results_{setting}.csv")
        res = analyze(setting, rows)
        res["reproduction_vs_2_exp_58"] = reproduce(setting, rows)
        results[setting] = res
        print_tables(setting, res)
        print("\nreproduction vs 2-Exp-58:", json.dumps({k: v["max_abs_diff"] if isinstance(v, dict) else v for k, v in res["reproduction_vs_2_exp_58"].items()}))
    (out_dir / "contrasts.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nwrote {out_dir / 'contrasts.json'}")


if __name__ == "__main__":
    main()

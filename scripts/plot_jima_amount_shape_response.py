"""Draw how the amount and the shape respond to the holiday flag and the discount depth.

The 28-day timeline (plot_jima_amount_shape_timeline.py) shows what is being
compared; this one shows the comparison itself at the unit the correlations are
taken over, 1500 series x 28 days. Days are grouped by covariate, and each group
gets the mean amount and the mean shape in SD units of that quantity, so the two
components sit on one axis. Bars are the mean over the seeds found, whiskers
their spread.

Reading it: the holiday flag lifts the amount and barely touches the shape, the
discount depth does the opposite, and the shape's response is concentrated in
the deepest days rather than spread over the range.

Usage:
    uv run --with matplotlib --with japanize-matplotlib \
        python scripts/plot_jima_amount_shape_response.py \
        --run-dir runs/2-Exp-44_component_interpretation_freshretailnet/dim10 \
        --out-dir figures/jima2026
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager


COLOR_AMOUNT = "#D9541E"
COLOR_SHAPE = "#2E7D32"
# Bin edges on the discount depth (1 - price ratio). The first bin is the days
# with no discount at all, which is 45% of the cells, and the last one is kept
# narrow because that is where the shape moves.
DEPTH_EDGES = (1e-9, 0.10, 0.20, 0.30, 0.45)
DEPTH_LABELS = ("割引なし", "〜0.10", "〜0.20", "〜0.30", "〜0.45", "0.45〜")


def use_japanese_font() -> None:
    candidates = []
    spec = importlib.util.find_spec("japanize_matplotlib")
    if spec is not None and spec.submodule_search_locations:
        candidates.append(Path(spec.submodule_search_locations[0]) / "fonts" / "ipaexg.ttf")
    candidates += [
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"),
    ]
    for path in candidates:
        if path.exists():
            font_manager.fontManager.addfont(str(path))
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=str(path)).get_name()
            plt.rcParams["axes.unicode_minus"] = False
            return
    raise SystemExit("no Japanese font found; rerun with `uv run --with japanize-matplotlib`")


def seed_response(variant_dir: Path) -> dict[str, list[float]]:
    load = lambda name: np.load(variant_dir / f"{name}.npy").astype(np.float64)  # noqa: E731
    observed, day, interaction = load("observed"), load("day_component"), load("interaction_component")
    covariates = load("day_covariates")
    counts = np.clip(observed.sum(axis=2), 1.0, None)
    amount = day[:, :, 0]
    shape = np.sqrt(np.maximum((interaction**2 * observed).sum(axis=2) / counts, 0.0))
    # SD units of each component, so the amount and the shape share one axis.
    amount = ((amount - amount.mean()) / amount.std()).ravel()
    shape = ((shape - shape.mean()) / shape.std()).ravel()

    depth = (1.0 - covariates[:, :, 0]).ravel()
    holiday = (covariates[:, :, 1] > 0.5).ravel()
    groups = [("平日", ~holiday), ("休日", holiday)]
    bounds = (-np.inf, *DEPTH_EDGES, np.inf)
    for position, label in enumerate(DEPTH_LABELS):
        groups.append((label, (depth >= bounds[position]) & (depth < bounds[position + 1])))

    return {
        label: [float(amount[mask].mean()), float(shape[mask].mean()), int(mask.sum())]
        for label, mask in groups
    }


def collect(run_dir: Path, variant: str) -> dict[str, dict[str, list[float]]]:
    per_seed = {}
    for seed_dir in sorted(run_dir.glob("seed_*")):
        variant_dir = seed_dir / variant
        if (variant_dir / "day_component.npy").exists():
            per_seed[seed_dir.name] = seed_response(variant_dir)
    if not per_seed:
        raise FileNotFoundError(f"{run_dir}: no seed_*/{variant} with saved component arrays")
    return per_seed


def summarise(per_seed: dict[str, dict[str, list[float]]]) -> dict[str, dict[str, float]]:
    labels = next(iter(per_seed.values())).keys()
    summary = {}
    for label in labels:
        rows = np.array([seed[label][:2] for seed in per_seed.values()])
        summary[label] = {
            "amount_mean": float(rows[:, 0].mean()),
            "amount_sd": float(rows[:, 0].std()),
            "shape_mean": float(rows[:, 1].mean()),
            "shape_sd": float(rows[:, 1].std()),
            "cells": int(next(iter(per_seed.values()))[label][2]),
        }
    return summary


def draw(summary: dict[str, dict[str, float]], out_dir: Path, stem: str, seeds: int) -> list[Path]:
    figure, (left, right) = plt.subplots(
        1, 2, figsize=(11.0, 4.4), gridspec_kw={"width_ratios": [1.0, 2.6], "wspace": 0.12}, sharey=True
    )

    def panel(axis, labels: tuple[str, ...], title: str) -> None:
        positions = np.arange(len(labels))
        for offset, (key, color, name) in enumerate(
            ((("amount_mean", "amount_sd"), COLOR_AMOUNT, "量（日成分）"), (("shape_mean", "shape_sd"), COLOR_SHAPE, "形（交互作用）"))
        ):
            means = [summary[label][key[0]] for label in labels]
            spreads = [summary[label][key[1]] for label in labels]
            axis.bar(
                positions + (offset - 0.5) * 0.38,
                means,
                width=0.36,
                yerr=spreads,
                color=color,
                label=name,
                error_kw={"ecolor": "#555555", "elinewidth": 1.0, "capsize": 3},
                zorder=3,
            )
        axis.axhline(0.0, color="#777777", linewidth=0.9, zorder=2)
        axis.set_xticks(positions)
        # The deepest bin is the one carrying the shape, and it is also the
        # thinnest, so every group states how many cells it stands on.
        axis.set_xticklabels(
            [f"{label}\n{summary[label]['cells'] / 420:.0f}%" for label in labels], fontsize=10.5
        )
        axis.set_title(title, fontsize=12, pad=10)
        axis.tick_params(axis="x", length=0)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)

    panel(left, ("平日", "休日"), "休日かどうか")
    panel(right, DEPTH_LABELS, "割引の深さ（1 − 価格比）")
    left.set_ylabel("その成分の SD を単位にした平均", fontsize=10.5)
    left.legend(frameon=False, fontsize=10.5, loc="upper left")
    right.spines["left"].set_visible(False)
    right.tick_params(axis="y", length=0)

    figure.text(
        0.012,
        0.045,
        f"1500 系列 × 28 日を共変量で層別し、各層の量と形の平均を取った（{seeds} seed の平均、ひげは seed 間の幅）。"
        "ラベル下は全セルに占めるその層の割合\n"
        "休日は量だけを持ち上げ、割引は深いところで形だけが跳ねる。縦軸はそれぞれの成分の SD 単位",
        ha="left",
        va="center",
        fontsize=9.5,
        color="#444444",
        linespacing=1.5,
    )
    figure.subplots_adjust(left=0.085, right=0.985, top=0.9, bottom=0.2)

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for suffix in ("png", "pdf"):
        path = out_dir / f"{stem}.{suffix}"
        figure.savefig(path, dpi=200)
        written.append(path)
    plt.close(figure)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-dir", type=Path, required=True, help="2-Exp-44 dim10 directory holding seed_*/")
    parser.add_argument("--variant", default="output_decomp_centered")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stem", default="amount_shape_response")
    args = parser.parse_args()

    use_japanese_font()
    per_seed = collect(args.run_dir, args.variant)
    summary = summarise(per_seed)
    written = draw(summary, args.out_dir, args.stem, len(per_seed))

    payload = {"variant": args.variant, "seeds": sorted(per_seed), "groups": summary}
    (args.out_dir / f"{args.stem}_metrics.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    for path in written:
        print(f"wrote {path}")


if __name__ == "__main__":
    main()

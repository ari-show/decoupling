"""Draw the 28-day amount/shape timeline used in the JIMA 2026 discussion slide.

One series, 28 days, three stacked rows: the day-level covariates on top, the
day component (amount) in the middle, the interaction amplitude (shape) at the
bottom. The grey dots next to the bars are the model-free counterparts computed
straight from the raw residual, so the slide can say "the same direction shows
up without the model" and point at something.

Nothing is trained here. The arrays come from the 2-Exp-44 production run, the
same ones 2-Exp-47 aggregates over all series and days; this figure is the
single-series view of that table.

The representative series is picked by a rule, not by eye: among series with at
least ``--min-coverage`` observed cells, keep those where the holiday flag
correlates with the amount and the discount depth with the shape by at least
``--min-correlation``, then take the one with the widest gap between the
matching and the crossing correlation. ``--series`` overrides the rule.

Vertical scales carry no numbers on purpose: the bars of each row are scaled by
their own maximum, and the grey dots by theirs, so the rows and the two marks
are comparable in shape only, never in size.

Usage:
    uv run --with matplotlib --with japanize-matplotlib \
        python scripts/plot_jima_amount_shape_timeline.py \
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


# Days whose discount is deeper than this are drawn solid; 2-Exp-47 uses the
# same cut, because a non-zero discount sits on 99.6% of the (series, day) cells
# and only the deep ones work as a promotion indicator.
PROMO_DEPTH = 0.15
ARRAYS = ("observed", "residual", "day_component", "interaction_component", "day_covariates")

COLOR_AMOUNT = "#D9541E"
COLOR_SHAPE = "#2E7D32"
COLOR_DISCOUNT = "#5B4FCF"
COLOR_HOLIDAY = "#9E9E9E"
COLOR_EMPIRICAL = "#9E9E9E"
COLOR_SHADE = "#EFEFEF"


def use_japanese_font() -> None:
    """Register the IPAexGothic shipped with japanize-matplotlib.

    The package itself does not import on Python 3.13+ (it still reaches for
    distutils), but the font file it installs is all we need.
    """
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
    raise SystemExit(
        "no Japanese font found; rerun with `uv run --with japanize-matplotlib` "
        "or install fonts-noto-cjk"
    )


def schematic_fields(days: int = 28) -> dict[str, np.ndarray]:
    """An illustrative stand-in with the same panels and no data behind it.

    The real pooled correlations are 0.2-0.3 over 1500 x 28 points, so a single
    real series never looks this tidy. This mode exists for the version of the
    slide that says 模式図 out loud; everything else in this script draws the
    measured arrays.
    """
    generator = np.random.default_rng(20261024)
    index = np.arange(days)
    holiday = np.isin(index % 7, (5, 6))
    depth = np.zeros(days)
    depth[[2, 9, 12, 16, 19, 23]] = (0.34, 0.22, 0.12, 0.30, 0.09, 0.26)
    amount = 0.25 + 0.05 * generator.standard_normal(days) + 0.70 * holiday + 0.10 * depth
    shape = 0.30 + 0.05 * generator.standard_normal(days) + 0.05 * holiday + 1.60 * depth
    return {
        "amount": amount[None, :],
        "shape": np.abs(shape)[None, :],
        "empirical_amount": (amount + 0.12 * generator.standard_normal(days))[None, :],
        "empirical_shape": np.abs(shape + 0.12 * generator.standard_normal(days))[None, :],
        "discount_depth": depth[None, :],
        "holiday": holiday[None, :],
        "coverage": np.ones(1),
    }


def load_arrays(variant_dir: Path) -> dict[str, np.ndarray | list[str]]:
    missing = [name for name in ARRAYS if not (variant_dir / f"{name}.npy").exists()]
    if missing:
        raise FileNotFoundError(f"{variant_dir}: missing arrays: {', '.join(missing)}")
    arrays: dict[str, np.ndarray | list[str]] = {
        name: np.load(variant_dir / f"{name}.npy").astype(np.float64) for name in ARRAYS
    }
    arrays["columns"] = list(
        json.loads((variant_dir / "day_covariates.json").read_text(encoding="utf-8"))["columns"]
    )
    return arrays


def derived_fields(arrays: dict) -> dict[str, np.ndarray]:
    """Per (series, day) amount and shape, for the model and for the raw residual."""
    index = {name: position for position, name in enumerate(arrays["columns"])}
    observed, residual = arrays["observed"], arrays["residual"]
    counts = np.clip(observed.sum(axis=2), 1.0, None)
    # The empirical pair deliberately mirrors the model pair: the day mean of the
    # raw residual is its amount, the spread left once that mean is removed is
    # its shape. Both are taken over observed cells only.
    empirical_amount = (residual * observed).sum(axis=2) / counts
    empirical_shape = np.sqrt(
        np.maximum((((residual - empirical_amount[:, :, None]) ** 2) * observed).sum(axis=2) / counts, 0.0)
    )
    return {
        "amount": arrays["day_component"][:, :, 0],
        "shape": np.sqrt(
            np.maximum((arrays["interaction_component"] ** 2 * observed).sum(axis=2) / counts, 0.0)
        ),
        "empirical_amount": empirical_amount,
        "empirical_shape": empirical_shape,
        "discount_depth": 1.0 - arrays["day_covariates"][:, :, index["discount"]],
        "holiday": arrays["day_covariates"][:, :, index["holiday_flag"]] > 0.5,
        "coverage": observed.mean(axis=(1, 2)),
    }


def rowwise_correlation(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    left = left - left.mean(axis=1, keepdims=True)
    right = right - right.mean(axis=1, keepdims=True)
    norm = np.sqrt((left**2).sum(axis=1) * (right**2).sum(axis=1))
    return (left * right).sum(axis=1) / np.clip(norm, 1e-12, None)


def pooled_correlation(left: np.ndarray, right: np.ndarray) -> float:
    return float(np.corrcoef(left.ravel(), right.ravel())[0, 1])


def choose_series(fields: dict[str, np.ndarray], min_coverage: float, min_correlation: float) -> int:
    holiday = fields["holiday"].astype(float)
    depth = fields["discount_depth"]
    amount_holiday = rowwise_correlation(fields["amount"], holiday)
    shape_holiday = rowwise_correlation(fields["shape"], holiday)
    shape_discount = rowwise_correlation(fields["shape"], depth)
    amount_discount = rowwise_correlation(fields["amount"], depth)
    contrast = np.minimum(amount_holiday - shape_holiday, shape_discount - amount_discount)
    eligible = (
        (fields["coverage"] >= min_coverage)
        & (amount_holiday >= min_correlation)
        & (shape_discount >= min_correlation)
    )
    if not eligible.any():
        raise SystemExit(
            f"no series passes coverage >= {min_coverage} and correlation >= {min_correlation}; "
            "relax --min-coverage / --min-correlation or pass --series"
        )
    contrast = np.where(eligible, contrast, -np.inf)
    return int(np.argmax(contrast))


def scaled(values: np.ndarray) -> np.ndarray:
    """Normalise by the largest magnitude so the row carries no unit."""
    peak = np.abs(values).max()
    return values / peak if peak > 0 else values


def draw(
    fields: dict[str, np.ndarray], series: int, out_dir: Path, stem: str, caption: str, center_depth: bool
) -> list[Path]:
    days = np.arange(1, fields["amount"].shape[1] + 1)
    holiday = fields["holiday"][series]
    depth = fields["discount_depth"][series]
    deep = depth > PROMO_DEPTH

    figure, axes = plt.subplots(
        3, 1, figsize=(11.0, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.0, 1.5, 1.5], "hspace": 0.18}
    )
    top, middle, bottom = axes

    for axis in axes:
        for day in days[holiday]:
            axis.axvspan(day - 0.5, day + 0.5, color=COLOR_SHADE, zorder=0)
        axis.set_xlim(days[0] - 0.8, days[-1] + 0.8)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.set_yticks([])
        axis.tick_params(axis="x", length=0)

    # Row 1: the covariates of the day. The holiday flag is the shading itself,
    # marked once at the top so the band has a name.
    top.bar(days[holiday], np.full(holiday.sum(), 0.8), width=0.55, bottom=0.6, color=COLOR_HOLIDAY, zorder=3)
    # In the measured data a non-zero discount sits on nearly every day, so the
    # level says little and only the swing around the series' own median does.
    # That swing is also what the correlation sees, since it centres both sides.
    shown_depth = depth - np.median(depth) if center_depth else depth
    top.bar(
        days,
        scaled(shown_depth) * 0.75,
        width=0.55,
        bottom=-0.85,
        color=np.where(deep, COLOR_DISCOUNT, "#B9B3EC"),
        zorder=3,
    )
    top.axhline(-0.85, color="#999999", linewidth=0.8, zorder=2)
    top.set_ylim(-1.75 if center_depth else -1.0, 1.5)
    top.text(days[0] - 1.2, 1.0, "休日", ha="right", va="center", fontsize=11)
    top.text(days[0] - 1.2, -0.85, "割引の深さ", ha="right", va="center", fontsize=11)
    if center_depth:
        top.text(days[0] - 1.2, -1.3, "（中央値からの差）", ha="right", va="center", fontsize=8, color="#666666")

    panels = (
        (middle, "amount", "empirical_amount", COLOR_AMOUNT, "量", "その日の日成分", "休日の日に高い → 休日×量 +"),
        (bottom, "shape", "empirical_shape", COLOR_SHAPE, "形", "交互作用の RMS", "割引の深い日に高い → 割引×形 +"),
    )
    for axis, model_key, empirical_key, color, title, subtitle, note in panels:
        bars = scaled(fields[model_key][series])
        dots = scaled(fields[empirical_key][series])
        axis.bar(days, bars, width=0.55, color=color, zorder=3)
        axis.scatter(days, dots, s=16, color=COLOR_EMPIRICAL, zorder=4)
        axis.axhline(0.0, color="#999999", linewidth=0.8, zorder=2)
        floor = min(bars.min(), dots.min(), 0.0)
        axis.set_ylim(floor - 0.12, 1.42)
        axis.text(days[0] - 1.2, 0.72, title, ha="right", va="center", fontsize=14, color=color, weight="bold")
        axis.text(days[0] - 1.2, 0.38, subtitle, ha="right", va="center", fontsize=10)
        axis.text(days[-1] + 0.5, 1.26, note, ha="right", va="center", fontsize=11, color=color, weight="bold")

    bottom.set_xticks([days[0], days[len(days) // 2], days[-1]])
    bottom.set_xticklabels([f"{days[0]}日", f"{days[len(days) // 2]}日", f"{days[-1]}日"], fontsize=11)
    lines = caption.count("\n") + 1
    figure.text(0.15, 0.03 * lines, caption, ha="left", va="center", fontsize=9.5, color="#444444", linespacing=1.5)
    figure.subplots_adjust(left=0.15, right=0.98, top=0.97, bottom=0.07 + 0.045 * lines)

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for suffix in ("png", "pdf"):
        path = out_dir / f"{stem}.{suffix}"
        figure.savefig(path, dpi=200)
        written.append(path)
    plt.close(figure)
    return written


def report(fields: dict[str, np.ndarray], series: int) -> dict:
    holiday = fields["holiday"].astype(float)
    depth = fields["discount_depth"]
    pairs = {
        "holiday_amount": ("amount", holiday),
        "holiday_shape": ("shape", holiday),
        "discount_amount": ("amount", depth),
        "discount_shape": ("shape", depth),
    }
    summary: dict[str, dict[str, float]] = {"series": series, "pooled": {}, "series_level": {}, "empirical_pooled": {}}
    for name, (key, covariate) in pairs.items():
        summary["pooled"][name] = round(pooled_correlation(fields[key], covariate), 3)
        summary["series_level"][name] = round(float(rowwise_correlation(fields[key], covariate)[series]), 3)
        summary["empirical_pooled"][name] = round(
            pooled_correlation(fields[f"empirical_{key}"], covariate), 3
        )
    summary["coverage"] = round(float(fields["coverage"][series]), 3)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-dir", type=Path, help="2-Exp-44 dim10 directory holding seed_*/")
    parser.add_argument(
        "--schematic",
        action="store_true",
        help="draw the illustrative version instead of the measured arrays",
    )
    parser.add_argument("--seed", type=int, default=17, help="seed whose arrays are drawn")
    parser.add_argument("--variant", default="output_decomp_centered")
    parser.add_argument("--series", type=int, default=None, help="series index; default picks one by rule")
    parser.add_argument("--min-coverage", type=float, default=0.95)
    parser.add_argument("--min-correlation", type=float, default=0.25)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stem", default="amount_shape_timeline")
    args = parser.parse_args()

    use_japanese_font()
    if args.schematic:
        fields, series = schematic_fields(), 0
        caption = "模式図：1 系列の 28 日分。棒＝提案モデルの成分、灰点＝実測のみ（生の残差の日平均と、日平均を引いた RMS）"
    else:
        if args.run_dir is None:
            raise SystemExit("--run-dir is required unless --schematic is given")
        fields = derived_fields(load_arrays(args.run_dir / f"seed_{args.seed}" / args.variant))
        series = (
            args.series
            if args.series is not None
            else choose_series(fields, args.min_coverage, args.min_correlation)
        )
        caption = (
            f"実測：FreshRetailNet の 1 系列（#{series}）の 28 日分。"
            "棒＝提案モデルの成分、灰点＝生の残差から直接出した日平均と、日平均を引いた RMS\n"
            "縦軸は行ごと・棒と点それぞれで最大値を 1 に揃えてあり、大きさは比較できない。"
            "向きの主張は 1500 系列 × 28 日の相関（量×休日 0.238、形×割引 0.214）が担う"
        )
    written = draw(fields, series, args.out_dir, args.stem, caption, center_depth=not args.schematic)

    summary = report(fields, series)
    summary["seed"] = None if args.schematic else args.seed
    summary["variant"] = "schematic" if args.schematic else args.variant
    (args.out_dir / f"{args.stem}_metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    for path in written:
        print(f"wrote {path}")


if __name__ == "__main__":
    main()

"""ゼミ資料（JIMA 以降の変化）用の図を生成する。

数値はすべて doc/2-Exp-NN_*.md の本番結果節から転記している（出典は各関数の docstring）。
実行:
    uv run --no-project --with matplotlib --with matplotlib-fontja \
        python doc/on-campus/zemi-after-jima/make_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib_fontja  # noqa: E402,F401  (日本語フォント IPAexGothic を登録)

OUT = Path(__file__).resolve().parent / "fig"

# 参照パレット（dataviz skill の categorical 1〜4 を固定順で使う）
SURFACE = "#ffffff"
TEXT = "#0b0b0b"
TEXT2 = "#52514e"
GRID = "#e6e5e0"
NEUTRAL = "#9a9a9a"
C_CENTERED = "#6250d6"  # JIMA スライドの「提案」と同じ紫
C_NOCENTER = "#eb6834"  # slot 2: 中心化なし
C_LATENT = "#1baf7a"  # slot 3: 潜在分割
C_UNIFIED = "#eda100"  # slot 4: 統一モデル

plt.rcParams.update(
    {
        "font.family": "IPAexGothic",
        "font.size": 11,
        "axes.facecolor": SURFACE,
        "figure.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT2,
        "axes.titlecolor": TEXT,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT2,
        "ytick.color": TEXT2,
        "legend.frameon": False,
        "legend.labelcolor": TEXT,
        "lines.linewidth": 2,
        "lines.markersize": 8,
    }
)


def _save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / name)


def _bar(ax, x, h, color, width, label=None, **kw):
    # 隣接バーの間に 2px の surface 色の隙間を作る
    return ax.bar(x, h, width=width, color=color, edgecolor=SURFACE, linewidth=2, label=label, **kw)


def fig1_budget_mae() -> None:
    """2-Exp-40（60/8）/ 2-Exp-46（120/16）/ 2-Exp-48（240/24）/ 2-Exp-54（480/48）。"""
    fig, ax = plt.subplots(figsize=(8, 4.4))
    budgets = [60, 120, 240, 480]
    centered = [0.04828, 0.04698, 0.04679, 0.04596]
    nc_b = [60, 240, 480]
    nocenter = [0.05422, 0.04832, 0.04437]

    ax.axhline(0.05443, color=NEUTRAL, linestyle="--", linewidth=1.5)
    ax.text(470, 0.05462, "経験的 ANOVA 0.0544（学習なし）", color=TEXT2, ha="right", va="bottom", fontsize=10)

    ax.plot(budgets, centered, color=C_CENTERED, marker="o", label="中心化あり（提案）")
    ax.plot(nc_b, nocenter, color=C_NOCENTER, marker="s", label="中心化なし")
    for b, v in zip(budgets, centered):
        dy = -18 if b == 240 else 9
        ax.annotate(f"{v:.4f}", (b, v), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=9.5, color=TEXT)
    for b, v in zip(nc_b, nocenter):
        dy = -18 if b == 480 else 9
        ax.annotate(f"{v:.4f}", (b, v), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=9.5, color=TEXT)

    ax.annotate("JIMA の主表（ここで止めていた）", xy=(60, 0.04828), xytext=(66, 0.0448),
                fontsize=10, color=TEXT2, arrowprops=dict(arrowstyle="->", color=TEXT2, lw=1))
    ax.annotate("480 で逆転\n（中心化ありは 4/5 seed 未収束）", xy=(470, 0.04430), xytext=(150, 0.0429),
                fontsize=10, color=TEXT2, arrowprops=dict(arrowstyle="->", color=TEXT2, lw=1))

    ax.set_xscale("log", base=2)
    ax.set_xticks(budgets, ["60 / 8", "120 / 16", "240 / 24", "480 / 48"])
    ax.minorticks_off()
    ax.set_xlabel("学習予算（epoch 上限 / patience）")
    ax.set_ylabel("補正後 MAE（小さいほど良い）")
    ax.set_ylim(0.0420, 0.0560)
    ax.set_title("学習を延ばすと、中心化なしが追いつき追い越す")
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.93))
    _save(fig, "F1_budget_mae.png")


def fig2_split_accuracy_vs_cancellation() -> None:
    """精度差: 2-Exp-40/48/54。打ち消し比: 2-Exp-55 結果 3、2-Exp-54。"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))
    budgets = [60, 240, 480]
    diff = [-0.00594, -0.00153, +0.00159]
    labels = ["−0.0059\n5勝0敗", "−0.0015\n5勝0敗", "+0.0016\n0勝5敗"]
    colors = [C_CENTERED, C_CENTERED, C_NOCENTER]
    xs = range(3)
    _bar(ax1, xs, diff, colors, 0.5)
    ax1.axhline(0, color=TEXT2, linewidth=1)
    for x, d, lab in zip(xs, diff, labels):
        ax1.text(x, d + (0.0004 if d > 0 else -0.0004), lab, ha="center", va="bottom" if d > 0 else "top", fontsize=10, color=TEXT)
    ax1.set_xticks(list(xs), ["60 / 8", "240 / 24", "480 / 48"])
    ax1.set_ylim(-0.0078, 0.0035)
    ax1.set_ylabel("中心化あり − なし（MAE 差）")
    ax1.text(2.45, -0.0072, "↓ 中心化ありが良い", ha="right", fontsize=9.5, color=TEXT2)
    ax1.text(-0.45, 0.0029, "↑ 中心化なしが良い", fontsize=9.5, color=TEXT2)
    ax1.set_title("精度の差：符号まで変わる")
    ax1.grid(axis="x", visible=False)

    cb = [60, 120, 240, 480]
    cen = [1.7, 1.7, 1.7, 1.8]
    nc_b = [60, 240, 480]
    nc = [5.4, 3.7, 3.2]
    ax2.plot(cb, cen, color=C_CENTERED, marker="o", label="中心化あり")
    ax2.plot(nc_b, nc, color=C_NOCENTER, marker="s", label="中心化なし")
    for b, v in zip(cb, cen):
        ax2.annotate(f"{v:.1f}×", (b, v), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9.5, color=TEXT)
    for b, v in zip(nc_b, nc):
        ax2.annotate(f"{v:.1f}×", (b, v), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9.5, color=TEXT)
    ax2.axhline(1, color=NEUTRAL, linestyle=":", linewidth=1.2)
    ax2.text(62, 0.72, "1× = 打ち消しなし", ha="left", fontsize=9.5, color=TEXT2)
    ax2.set_xscale("log", base=2)
    ax2.set_xticks(cb, ["60", "120", "240", "480"])
    ax2.minorticks_off()
    ax2.set_xlabel("epoch 上限")
    ax2.set_ylabel("打ち消し比  Σ|成分| ÷ |Σ成分|")
    ax2.set_ylim(0, 6.3)
    ax2.set_title("成分の読みやすさ：中心化ありは不変")
    ax2.legend(loc="upper right")
    fig.tight_layout(w_pad=3)
    _save(fig, "F2_accuracy_vs_cancellation.png")


def fig3_leakage() -> None:
    """2-Exp-50（240/24、5 seed 平均）。"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1.15, 1]})
    models = [("中心化あり", C_CENTERED), ("中心化なし", C_NOCENTER), ("潜在分割", C_LATENT)]
    grid_vals = {"z_day を差し替え": [6.5e-7, 0.568, 0.400], "z_hour を差し替え": [9.3e-8, 0.362, 0.383]}
    obs_vals = {"z_day を差し替え": [0.165, 0.543, 0.397], "z_hour を差し替え": [0.249, 0.357, 0.407]}
    w = 0.26

    for ax, vals, title, log in [
        (ax1, grid_vals, "全セル上の漏れ比（対数軸）", True),
        (ax2, obs_vals, "観測セル上（欠品を除く）", False),
    ]:
        for i, (name, col) in enumerate(models):
            xs = [g + (i - 1) * w for g in range(2)]
            hs = [vals[k][i] for k in vals]
            _bar(ax, xs, hs, col, w, label=name)
            for x, h in zip(xs, hs):
                txt = f"{h:.0e}".replace("e-0", "e-") if h < 1e-3 else f"{h:.2f}"
                ax.text(x, h * (1.4 if log else 1) + (0 if log else 0.012), txt, ha="center", va="bottom", fontsize=9, color=TEXT)
        ax.set_xticks([0, 1], list(vals))
        ax.grid(axis="x", visible=False)
        ax.set_title(title)
        if log:
            ax.set_yscale("log")
            ax.set_ylim(3e-8, 5)
            ax.set_ylabel("他の軸への漏れ ÷ 意図した変化")
        else:
            ax.set_ylim(0, 0.68)
    h, l = ax1.get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("片方の軸の潜在を差し替えても、中心化ありは他の軸が動かない", x=0.01, ha="left", fontsize=13, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=3)
    _save(fig, "F3_swap_leakage.png")


def fig4_cancellation_by_baseline() -> None:
    """2-Exp-55 結果 2（240/24、5 seed 平均、観測セル上）。"""
    fig, ax = plt.subplots(figsize=(9, 4.6))
    bases = ["系列平均\n(series_mean)", "直近 7 日\n同時間帯平均", "直近 1 日\n同時間帯平均", "曜日×時間帯\n平均"]
    cen_abs = [0.07222, 0.04065, 0.01734, 0.00055]
    nc_abs = [0.15221, 0.13416, 0.13246, 0.13183]
    total = [0.04152, 0.02116, 0.00876, 0.00055]  # centered の |Σ成分|（no_center もほぼ同じ）
    cen_ratio = ["1.7×", "1.9×", "2.0×", "1.0×"]
    nc_ratio = ["3.7×", "7.0×", "143×", "1477×"]
    w = 0.34
    xs = range(4)
    _bar(ax, [x - w / 2 for x in xs], cen_abs, C_CENTERED, w, label="中心化あり：Σ|成分|")
    _bar(ax, [x + w / 2 for x in xs], nc_abs, C_NOCENTER, w, label="中心化なし：Σ|成分|")
    ax.scatter([x - w / 2 for x in xs], total, marker="_", s=500, color=TEXT, linewidths=2.5, zorder=3, label="実際に必要な和 |Σ成分|")
    for x, v, r in zip(xs, cen_abs, cen_ratio):
        ax.text(x - w / 2, v + 0.003, r, ha="center", va="bottom", fontsize=10, color=TEXT)
    for x, v, r in zip(xs, nc_abs, nc_ratio):
        ax.text(x + w / 2, v + 0.003, r, ha="center", va="bottom", fontsize=10, color=TEXT)
    ax.set_xticks(list(xs), bases)
    ax.set_ylabel("成分の大きさの合計 Σ|成分|")
    ax.set_ylim(0, 0.185)
    ax.grid(axis="x", visible=False)
    ax.set_title("中心化なしは課題によらず成分が同じ大きさ。打ち消し合って和を作る")
    ax.text(3.45, 0.172, "バー上の数字 = 打ち消し比", ha="right", fontsize=9.5, color=TEXT2)
    ax.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.5, -0.17))
    _save(fig, "F4_cancellation_by_baseline.png")


def fig5_baseline_diagnosis() -> None:
    """振幅倍率: 2-Exp-53。oracle held-out（hour, uncentered）と実測改善率（centered）: 2-Exp-55 結果 1・2。"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), gridspec_kw={"width_ratios": [1, 1.35]})
    bases = ["系列平均", "直近7日\n同時間帯", "直近1日\n同時間帯", "曜日×\n時間帯"]
    amp = [46.32, 3.35, 7.65, 0.00]
    xs = range(4)
    _bar(ax1, xs, amp, NEUTRAL, 0.55)
    for x, v in zip(xs, amp):
        ax1.text(x, v + 0.8, f"{v:.1f}×", ha="center", va="bottom", fontsize=10, color=TEXT)
    ax1.set_xticks(list(xs), bases)
    ax1.set_ylabel("帰無分布 95% 点に対する倍率")
    ax1.set_ylim(0, 53)
    ax1.grid(axis="x", visible=False)
    ax1.set_title("(a) 残差の時間帯振幅（学習前に測れる）")

    oracle = [30.44, -3.13, -9.33, -5.64]
    actual = [32.84, 7.51, 1.95, -0.73]
    w = 0.36
    _bar(ax2, [x - w / 2 for x in xs], oracle, "#6d6c66", w, label="時間帯 oracle（評価に使っていないセル）")
    _bar(ax2, [x + w / 2 for x in xs], actual, C_CENTERED, w, label="実際の改善率（中心化あり）")
    for x, v in zip(xs, oracle):
        ax2.text(x - w / 2, v + (0.8 if v >= 0 else -0.8), f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=9.5, color=TEXT)
    for x, v in zip(xs, actual):
        ax2.text(x + w / 2, v + (0.8 if v >= 0 else -0.8), f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=9.5, color=TEXT)
    ax2.axhline(0, color=TEXT2, linewidth=1)
    ax2.set_xticks(list(xs), bases)
    ax2.set_ylabel("相対 MAE 改善（%）")
    ax2.set_ylim(-14, 38)
    ax2.grid(axis="x", visible=False)
    ax2.set_title("(b) 使える構造があるのは系列平均だけ")
    ax2.legend(loc="upper right", fontsize=9.5)
    fig.tight_layout(w_pad=3)
    _save(fig, "F5_baseline_diagnosis.png")


def fig6_future_day() -> None:
    """horizon 2 日: 2-Exp-43（mask_sales_only）。horizon 7 日: 2-Exp-51 / 2-Exp-52。セル加重の改善率。"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), gridspec_kw={"width_ratios": [1, 1.2]})
    models = [("経験的 ANOVA", NEUTRAL), ("現行（中心化あり）", C_CENTERED), ("統一モデル", C_UNIFIED)]
    vals = {"未来 2 日": [19.0, 23.7, 29.2], "未来 7 日": [19.6, 23.6, 28.7]}
    w = 0.26
    for i, (name, col) in enumerate(models):
        xs = [g + (i - 1) * w for g in range(2)]
        hs = [vals[k][i] for k in vals]
        _bar(ax1, xs, hs, col, w, label=name)
        for x, h in zip(xs, hs):
            ax1.text(x, h + 0.5, f"{h:.1f}", ha="center", va="bottom", fontsize=9.5, color=TEXT)
    ax1.set_xticks([0, 1], list(vals))
    ax1.set_ylabel("未来日の MAE 改善率（%）")
    ax1.set_ylim(0, 35)
    ax1.grid(axis="x", visible=False)
    ax1.set_title("(a) 未来日では統一モデルが強い")
    ax1.legend(loc="upper center", ncol=3, fontsize=9, bbox_to_anchor=(0.5, -0.1))

    comps = ["global", "day", "hour", "interaction"]
    cur = [0.0073, 0.0176, 0.2893, 0.0368]
    uni = [0.0258, 0.0257, 0.3359, 0.2508]
    w2 = 0.36
    xs = range(4)
    _bar(ax2, [x - w2 / 2 for x in xs], cur, C_CENTERED, w2, label="現行（中心化あり）")
    _bar(ax2, [x + w2 / 2 for x in xs], uni, C_UNIFIED, w2, label="統一モデル")
    for x, a, b in zip(xs, cur, uni):
        ax2.text(x - w2 / 2, a + 0.006, f"{a:.3f}", ha="center", va="bottom", fontsize=8.5, color=TEXT)
        ax2.text(x + w2 / 2, b + 0.006, f"{b:.3f}", ha="center", va="bottom", fontsize=8.5, color=TEXT)
    ax2.set_xticks(list(xs), comps)
    ax2.set_ylabel("残差分散への寄与")
    ax2.set_ylim(0, 0.39)
    ax2.grid(axis="x", visible=False)
    ax2.set_title("(b) その差はほぼ交互作用成分から来る")
    ax2.legend(loc="upper left", fontsize=9.5)
    fig.tight_layout(w_pad=3)
    _save(fig, "F6_future_day_unified.png")


def fig7_component_metrics_budget() -> None:
    """centered の成分指標。2-Exp-48 / 2-Exp-54 の予算系列表（12 は 2-Exp-35）。"""
    budgets = [12, 60, 120, 240, 480]
    moving = [
        ("交互作用の分散寄与", [0.0183, 0.0214, 0.0328, 0.0427, 0.0733], "{:.3f}", (0, 0.09)),
        ("交互作用 ÷ 日（1 超で交互作用が大）", [2.9, 0.80, 1.28, 1.44, 1.98], "{:.2f}", (0, 3.5)),
        ("交互作用の rank-1 比", [None, 0.991, 0.957, 0.850, 0.751], "{:.2f}", (0, 1.15)),
    ]
    stable = [
        ("時間帯の分散寄与（4 成分で最大）", [0.330, 0.362, 0.336, 0.349, 0.345], "{:.2f}", (0, 0.45)),
        ("時間帯シェアと改善幅の相関", [None, 0.725, 0.720, 0.748, 0.715], "{:.2f}", (0, 1.0)),
        ("global 成分の bias（全体 bias の大半）", [None, -0.305, -0.305, -0.270, -0.266], "{:.2f}", (-0.45, 0)),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.6))
    for row, group in enumerate([moving, stable]):
        col = C_CENTERED
        for ax, (name, vals, fmt, ylim) in zip(axes[row], group):
            pts = [(b, v) for b, v in zip(budgets, vals) if v is not None]
            bx, by = zip(*pts)
            ax.plot(bx, by, color=col, marker="o")
            for b, v in pts:
                ax.annotate(fmt.format(v), (b, v), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5, color=TEXT)
            ax.set_xscale("log", base=2)
            ax.set_xticks(budgets, [str(b) for b in budgets])
            ax.minorticks_off()
            ax.set_title(name, fontsize=11)
            ax.set_ylim(*ylim)
    for ax in axes[1]:
        ax.set_xlabel("epoch 上限")
    fig.text(0.005, 0.93, "学習量で動く → 条件付きでしか言えない", fontsize=12, fontweight="bold", color=TEXT)
    fig.text(0.005, 0.47, "学習量で動かない → 考察の中核に置ける", fontsize=12, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.92), h_pad=4.5)
    _save(fig, "F7_component_metrics_budget.png")


if __name__ == "__main__":
    fig1_budget_mae()
    fig2_split_accuracy_vs_cancellation()
    fig3_leakage()
    fig4_cancellation_by_baseline()
    fig5_baseline_diagnosis()
    fig6_future_day()
    fig7_component_metrics_budget()

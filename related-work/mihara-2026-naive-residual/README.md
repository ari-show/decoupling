# Mihara (2026): naive 基準の残差学習の再現（FreshRetailNet 未来日シナリオ）

Chihiro Mihara, "Residual Learning Framework for Time Series Forecasting Based on Naive Baselines",
第 40 回人工知能学会全国大会, 4Yin-A-33, 2026.

ブランチ: `related-work/mihara-2026-naive-residual`　実施日: 2026-12-08

## 結論

1. **論文の傾向は本シナリオでも出た。** 単純な足し込み (a) は NN 単体より悪化し、重み結合 (b) と罰則は改善した。改善幅は小さい。
2. **論文の構成の最良（DLinear (b) + 罰則）は未来日 MAE 0.05879。** 学習なしの naive（0.06190）より良いが、提案手法 `output_decomp_centered`（0.05719）に 0.0015、統一モデル（0.05342）に 0.0052 届かない。
3. **ただし単純なモデルの限界は学習設定で動く。** DLinear の重み初期値を「入力平均」にすると、NN 単体が 0.05771 になり、提案手法との差は 0.0006 まで縮む。この値は検証 MAE でも全条件中で最良だった。`output_decomp_centered` の優位を「約 1〜3%」より大きく書く根拠はない。

## 論文の手法

周期 P の過去 n 周期の同位相平均を naive 予測とし、NN の出力と結合する。

```text
(a) Ŷ = Naive(X) + Neural(X)
(b) Ŷ = w·Naive(X) + (1 − w)·Neural(X)      w は学習
†   L = e_Neural + α·max(0, e_Neural − e_Naive)
```

## 本シナリオへの対応づけ

| 論文 | 本再現 |
|---|---|
| 系列（チャネル） | 店舗×商品の系列。train 6000 / valid 1500 / test 1500 |
| 入力長・horizon | 可視 21 日（504 点）→ 未来 7 日（168 点） |
| naive（周期 P、n 周期） | `daily7`（同時間帯の直近 7 日平均）と `weekly3`（同曜日同時間帯の 3 週平均） |
| 指標 MAE・改善率 | 隠した 7 日の非欠品セルの MAE。改善率は 2-Exp-52 と同じ `series_mean` 比。論文式の系列平均改善率は `rate_vs_*` として保存 |

データ読み込み、基準値、未来日マスク、`future_holdout_metrics` は本リポジトリの実装を呼ぶ。`series_mean` の未来日 MAE は 0.07488 で 2-Exp-52 と一致した。

### 論文からの差分

- **α は論文に記載がない。** 1.0 を主とし、0.5 / 2 / 5 を感度として回した。
- **欠品**: naive と損失は非欠品セルのみ。NN 入力の欠品セルは同時間帯平均で埋めた。
- **DLinear の系列別重み版は未実施。** train と test の系列が別なので、系列ごとの重みは持ち越せない。
- **学習手順**: 論文は学習+検証期間で再学習する。本再現は valid 系列の MAE（罰則なし）で早期終了し、再学習しない。AdamW lr 1e-3、batch 128、最大 240 epoch、patience 24。
- **PatchTST** は patch 16 / stride 8 / 3 層 / instance normalization の自前実装で、著者のコードではない。
- **DLinear の初期値**は PyTorch の標準を主結果にした。
- **`dlinear_cov` は論文にない追加条件**（未来日の共変量を小さな MLP で足す）。

## 結果

5 seed 平均 ± SD。学習したモデルの未来日 bias はすべて負（−0.017〜−0.029）で、naive（約 −0.006〜−0.008）より大きい。

| 手法 | 未来日 MAE | `series_mean` 比 |
|---|---:|---:|
| naive `daily7`（学習なし） | 0.06190 | 17.3% |
| naive `weekly3`（学習なし） | 0.06382 | 14.8% |

naive `daily7` との結合:

| 構成 | DLinear | PatchTST |
|---|---:|---:|
| NN 単体 | 0.05989 ± 0.00022 | 0.05993 ± 0.00009 |
| NN 単体 + 罰則 | 0.05976 ± 0.00020 | 0.05987 ± 0.00020 |
| (a) | 0.06169 ± 0.00014 | 0.06311 ± 0.00026 |
| (a)† | 0.06166 ± 0.00008 | 0.06253 ± 0.00020 |
| (b) | 0.05887 ± 0.00014 | 0.05919 ± 0.00014 |
| (b)† | **0.05879 ± 0.00006** | **0.05900 ± 0.00016** |

- `weekly3` との結合は、どの構成も `daily7` より悪かった。
- DLinear の NN 単体との系列対応の差（95% bootstrap）: (a) +0.0018 [+0.0015, +0.0021]、(b) −0.0010 [−0.0012, −0.0008]、(b)† −0.0011 [−0.0013, −0.0009]。
- 学習された w は 0.40〜0.52。
- α を 0.5〜5 に変えても、(b)† の MAE の変化は 0.0004 以内。

### 提案手法との比較

2-Exp-52 の checkpoint を、当時のコード（`c1afd4b`）で読み直して推論した（再学習なし）。MAE は 2-Exp-52 の値と一致した。差は系列ごとの MAE（seed 平均）の対応差で、正は本研究側が良いことを示す。

| 比較 | 差 | 95% 区間 |
|---|---:|---|
| DLinear (b)† − `output_decomp_centered` | +0.00151 | [+0.00114, +0.00198] |
| PatchTST (b)† − `output_decomp_centered` | +0.00175 | [+0.00142, +0.00216] |
| DLinear 単体（平均初期値）− `output_decomp_centered` | +0.00058 | [+0.00011, +0.00119] |
| DLinear (b)† − `unified_single_decoder` | +0.00515 | [+0.00472, +0.00565] |

区間は系列の抽出のばらつきだけを表し、seed のばらつきは含まない。提案手法の seed 間 SD は 0.0006 で、上の 3 行目の差と同じ大きさである。

### 感度: DLinear の初期値

| 構成（`daily7`） | 標準初期値 | 平均初期値 |
|---|---:|---:|
| NN 単体 | 0.05989 | 0.05771 |
| (a) | 0.06169 | 0.06098 |
| (b) | 0.05887 | 0.05811 |
| (b)† | 0.05879 | 0.05817 |

平均初期値では (b) と罰則の上乗せが消える（NN 単体が最良）。(a) の悪化はどちらでも出る。「(b) が効く」は DLinear では初期値に依存する。平均初期値の最良 epoch は 2 前後で、非常に早く止まる。

### 追加条件: 共変量（`dlinear_cov`）

未来日 MAE は 0.064〜0.073 で、共変量なしより悪く、seed 間のばらつきも大きい。検証 MAE は共変量なしと近い値なので、検証では見えない失敗である。

## 評価条件についての注意

train / valid の窓は 2024 年 3〜4 月、test の窓は train split の末尾（5 月末〜6 月）である。split の平均気温は train 全体 22℃ に対し eval 29℃ だった。この期間のずれは提案手法の評価にも共通する。共変量版の失敗と早期終了の早さはこのずれで説明できる可能性があるが、**検証していない**。

## 本研究との違い

| 観点 | Mihara (2026) | 本研究 |
|---|---|---|
| 基準値の使い方 | 予測の結合相手と、損失の罰則 | 残差を作る固定の基準値 |
| 分解 | なし | 系列 / 日 / 時間帯 / 交互作用 |
| 未来日の共変量 | 使わない | 使う |
| 学習の対象 | 未来 7 日を直接 | 窓全体（未来日の売上は隠す） |

提案手法との差には、分解の有無、共変量、学習の対象の違いが混ざっている。どれが効いたかは分離していない。

## 再現手順

`data/freshretailnet` が必要。GPU（RTX 5060 Ti）で全条件 40 分前後。

```bash
PYTHONPATH=src python related-work/mihara-2026-naive-residual/run_reproduction.py --config related-work/mihara-2026-naive-residual/config.json --out related-work/mihara-2026-naive-residual/results
```

比較は 2-Exp-52 の checkpoint と当時のコードが必要（引数は [compare_proposed.py](compare_proposed.py) の冒頭）。

平均初期値の感度は `config.json` の `dlinear.init` を `"mean"` にして回す。

保存した結果: [results_runs.json](results/results_runs.json)（主結果）、[sensitivity_dlinear_mean_init.json](results/sensitivity_dlinear_mean_init.json)、[compare_proposed.json](results/compare_proposed.json)。主結果の DLinear 系は初期値を直した再実行で、PatchTST は最初の実行の値である（`run.log` に両方ある）。

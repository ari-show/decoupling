# 提案手法の実装仕様（特徴量・埋め込み・エンコーダ）

作成日: 2026-11-29
対象: JIMA 主提案 `output_decomp_centered`（2-Exp-40、[configs/2-Exp-40_jima_main_results_freshretailnet.json](../../configs/2-Exp-40_jima_main_results_freshretailnet.json)）
関連: [formulation.md](formulation.md)、[../2-Exp-40_jima_main_results.md](../2-Exp-40_jima_main_results.md)、[../2-Exp-30_future_day_component.md](../2-Exp-30_future_day_component.md)、[../2-Exp-49_masked_day_training.md](../2-Exp-49_masked_day_training.md)

論文・発表で実装の詳細（Feature Engineering / Feature Embedding / Encoder Architecture）を問われたときに、
コードの事実として答えられるように整理したもの。記述はコードの読解に加え、FreshRetailNet の前処理済みキャッシュ
（`data/freshretailnet/cache/` の train 7500 系列・eval 1500 系列）を実際に読んで確認した。

## 0. 注意すべき点（要対応・要明記）

| # | 内容 | 影響 | 対応案 |
|---|---|---|---|
| 1 | **【対応済み】2-Exp-40 の曜日 sin/cos は暦の曜日ではなく窓内の日番号 `i % 7`**（[data.py:96](../../src/decoupled_ts/data.py)、[data.py:224](../../src/decoupled_ts/data.py)） | train の窓は train split の 1〜28 日目、test の窓は 63〜90 日目。62 mod 7 = 6 なので同じ特徴値が 1 日ずれた曜日を指す。`holiday_flag`（週末とみられる）は train で窓内 2,3 日目、test で 3,4 日目 | 2-Exp-58（[ari-show/decoupling#75](https://github.com/ari-show/decoupling/pull/75)、merge 済み）で `dataset.weekday_source: "calendar"`（`dt` の曜日）を追加して比較した。窓内 corrected MAE は 0.04828 → 0.04859（差 +0.00031 ± 0.00092、seed SD 以内）、未来日は 0.05482 → 0.05438（−0.00044 ± 0.00127、事前基準で支持されず）で、精度への影響は無い。**方針: 今後の提案手法は暦の曜日を使う**（新規 config で `"weekday_source": "calendar"` を明示する。既定値は旧挙動の `window_index` のまま）。主表は 2-Exp-40 のまま据え置き、発表・論文では「2-Exp-40 の曜日特徴は窓内の日番号から作った。暦の曜日に直しても結果は seed のばらつき以内（2-Exp-58）」と注記する |
| 2 | **test 系列は学習系列と同じ store×product**（test 1500 系列すべてが学習 0〜5999 系列に含まれる。validation 6000〜7499 とは重複なし） | 期間は重ならない（学習: 1〜28 日目、test: 63〜90 日目）が、「未知の系列への汎化」ではなく「既知の系列の後の期間」の評価 | 論文で評価設定として明記する。系列ごと分けた評価が必要なら別途行う |
| 3 | **主実験は窓内の再構成で、予測ではない** | 入力 ch0 は残差 $r$ そのもので、損失も同じ $r$ にかかる。2 日先の売上 `target` は計算されるが残差パイプラインでは未使用 | 「予測精度」ではなく「残差の分解・再構成」として書く。未来への外挿は 2-Exp-30/39 の未来日設定を根拠にする |
| 4 | 中心化は mask なしで全セルの平均を引く | 経験的 ANOVA（mask 付き平均）と定義が非対称。欠品が多い系列では、中心化した成分の観測セル上の平均が厳密には 0 にならない | 論文では「全セルで平均 0」と定義どおりに書く |
| 5 | 共変量を正規化していない | 気温（約 19）・湿度（約 76）・降水量（0〜32）が、0/1 フラグや sin/cos と同じ入力にスケールを揃えずに入る | 標準化を入れるか、未実施として明記する |

## 1. Feature Engineering

### 1.1 使用カラム

1 系列 = (`store_id`, `product_id`)。入力は 13 チャネル × 672 時間（28 日 × 24 時間）で、
`infer_input_dim = 2 + 7 + 4 = 13`（[data.py:306](../../src/decoupled_ts/data.py)）。

| ch | 内容 | 粒度 | 値域（train キャッシュ） |
|---|---|---|---|
| 0 | `hours_sale` → 学習時に残差 $r=y-b$ に置き換え | 時間 | 0〜7.7、平均 0.037、SD 0.105 |
| 1 | `hours_stock_status`（1 = 欠品） | 時間 | 0/1、平均 0.29 |
| 2 | `discount` | 日次を 24 時間に複製 | 0〜1、平均 0.92（1 = 値引きなしの価格比とみられる） |
| 3 | `holiday_flag` | 同上 | 0/1、平均 0.32 |
| 4 | `activity_flag` | 同上 | 0/1、平均 0.36 |
| 5 | `precpt` | 同上 | 0〜31.7 |
| 6 | `avg_temperature` | 同上 | 12.9〜27.2（test は 22.0〜29.6） |
| 7 | `avg_humidity` | 同上 | 28.9〜89.8 |
| 8 | `avg_wind_level` | 同上 | 1.03〜3.57 |
| 9, 10 | 時刻 sin/cos（周期 24） | 時間 | ±1 |
| 11, 12 | 曜日 sin/cos（周期 7）。2-Exp-40 は**窓内の日番号**、今後は暦の曜日（`weekday_source: "calendar"`、§0 #1） | 日 | ±1 |

静的 ID（`city_id`, `store_id`, `management_group_id`, カテゴリ 3 階層, `product_id`）は
`static_ids` として読み込むが、**モデルには入力しない**。`city_id` は評価用 subgroup にのみ使う。

### 1.2 元データから共変量を作る処理

- [data.py:149](../../src/decoupled_ts/data.py) `frame_to_examples`。
- train（self-target）: 系列ごとに日付順に並べ、先頭 30 日を取って、最初の 28 日を履歴、残り 2 日を `target` にする。
- test（eval-target）: train split の最後の 28 日を履歴にし、eval split の先頭 2 日を `target` にする。
- 日次共変量は `np.repeat(..., 24)` で時間方向に複製する。
- 同じ日の行が重複した場合（[data.py:126](../../src/decoupled_ts/data.py)）: 売上は合計、欠品は「1 系列でも観測できればその時間は観測」、共変量は平均。
- 分割（`validation_source: train_holdout`）: train = train split の 0〜5999 系列、valid = 6000〜7499 系列（同じ期間）、test = eval split に存在する先頭 1500 系列。

### 1.3 欠損値・欠品データの処理

- NaN の処理はコードに無い。キャッシュで数えた NaN は train・test とも 0 件。
- 必要な日数に満たない系列、eval 側に target が無い系列は捨てる。
- 欠品: `observed = (stock_status != 1)`（[data.py:113](../../src/decoupled_ts/data.py)）。これを mask の ch0 にする。観測率は train 70.9%、test 76.4%。
- 欠品時間の売上は補完せず、生の値を残す。代わりに、エンコーダの統計量・基準成分・損失・ANOVA のすべてで mask により重み 0 にする。
- ch1 以降の mask は常に 1（共変量は欠品の影響を受けない）。

### 1.4 基準成分の算出期間と計算方法

- 主実験は `baseline_method: series_mean`（[residual_experiments.py:35](../../src/decoupled_ts/residual_experiments.py)）。
- $b_i = \sum_{d,h} m_{i,d,h}\,y_{i,d,h} \,/\, \sum_{d,h} m_{i,d,h}$（系列ごとに、28×24 の窓のうち観測セルだけで平均した定数）。
- 事前計算ではなく、`residual_batch` でバッチごとにその場で計算する。
- 再構成するのと同じ窓から計算するので、観測セル上の残差平均は厳密に 0。
- 未来日マスク（`future_mask_days`）や日マスク（2-Exp-49）を使うときは、隠したセルを除いて $b$ を計算する。
- 他の選択肢: `weekday_same_hour_mean`、`same_hour_recent_mean`（直近 7 日の同時間平均）、`log1p_*`。

### 1.5 予測時点以降の情報の混入

- 主実験（窓内の再構成）: 予測時点という概念が無い。窓内のすべてのセル（目的変数の残差そのものを含む）がエンコーダに入る（§0 #3）。
- 未来日設定（2-Exp-30/39、`future_mask_days: 2`）:
  - 未来日は**窓の最後の 2 日**であり、実際の 29・30 日目ではない。
  - 隠すのは ch0（残差）と ch1（欠品）だけ。その 2 日の共変量は見えたまま。
  - 値引き・祝日・キャンペーンは事前に分かると考えられるが、**天候は実測値**なので、完全な天気予報があるのと同じ扱いになる。
  - Day エンコーダの GRU は一方向なので、$z_{d}$ はそれより後の日を見ない。Global・Hour エンコーダは見えている全日を使う。
  - 評価で使う観測 mask には、未来日の実際の欠品状態を使う（評価対象セルの選択のみ）。
- 系列の重複（§0 #2）。

## 2. Feature Embedding

| 項目 | 実装 |
|---|---|
| One-hot | 使っていない |
| `nn.Embedding` | 使っていない（ID はすべて未使用） |
| sin/cos | 時刻（周期 24）と曜日（周期 7）。曜日は 2-Exp-40 では窓内の日番号、今後は暦の曜日（§0 #1） |
| 正規化・標準化 | コードでは行っていない。売上はデータセット側ですでにスケーリング済みとみられる。気温・湿度などは生の値。`log1p` は選択肢としてあるが主実験では不使用 |
| 連結 | 全チャネルを `[B,13,672]` に積み、`flatten_to_grid` で `[B,28,24,13]` に並べ替える。各エンコーダは mask 付き平均と標準偏差を連結した 26 次元を入力にする。デコーダ側では潜在を連結せず、成分ごとの head 出力を加算する |

## 3. Encoder Architecture

実装は [retail_models.py](../../src/decoupled_ts/retail_models.py)、モデル本体は
[residual_models.py](../../src/decoupled_ts/residual_models.py) `OutputDecompositionResidualModel`。
各エンコーダは 13 チャネルの mask 付き平均と標準偏差（$\sqrt{\mathrm{var}+10^{-6}}$）を軸ごとに集約して受け取る。
`hidden_dim = 160`、dim10 設定（g/d/h/u = 10/10/10/8）。

| エンコーダ | 集約の仕方 | 構造 | 出力 | パラメータ数 |
|---|---|---|---|---|
| Global | 全セルで集約 → `[B,26]` | Linear(26→160) → ReLU → Linear(→10) | $z_g$ `[B,10]` | 5,930 |
| Day | 時間方向に集約 → `[B,28,26]` | Linear(26→160) + ReLU → GRU(160, 1 層, 一方向) → Linear(→10) | $z_d$ `[B,28,10]` | 160,490 |
| Hour | 日方向に集約 → `[B,24,26]` | Linear(26→160) → ReLU → Linear(→10) | $z_h$ `[B,24,10]` | 5,930 |
| Interaction | $z_d$ と $z_h$ を各セルに広げて連結 → `[B,28,24,20]` | Linear(20→160) → ReLU → Linear(→8) | $z_u$ `[B,28,24,8]` | 4,648 |
| Head（g/d/h） | — | Linear(→160) → ReLU → Dropout(0.1) → Linear(→1) | スカラー成分 | 1,921 × 3 |
| Head（u） | — | 同上 | スカラー成分 | 1,601 |

- 合計: **dim10 で 184,362、dim4 で 175,380**。約 87% が Day エンコーダ（主に GRU）。
- main（eb73bc3 時点）では Day/Hour エンコーダが `AxisEncoder` に統一され、`model.day_encoder` / `model.hour_encoder`（`mlp` / `mlp_wide` / `gru`）で構造を選べる。既定値は Day = `gru`、Hour = `mlp` で上表と同じ構造になる（パラメータ数も一致することを確認済み）。共有 backbone を使う `UnifiedDecompositionResidualModel` も追加されているが、2-Exp-40 の主提案では使わない。
- CNN・LSTM は使っていない。系列方向の再帰は Day エンコーダの GRU のみ。
- Interaction エンコーダは入力データを直接見ず、$z_d$ と $z_h$ だけから作る。
- 集約の副作用（平均と標準偏差しか使わないため、実質的に情報を持たないチャネルがある）:
  - Global: `series_mean` 基準では残差の平均が 0 なので、残差について使えるのは標準偏差だけ。
  - Day: 時刻 sin/cos は日ごとに平均すると定数になる。日次共変量の日内標準偏差はほぼ 0。
  - Hour: 曜日 sin/cos は 28 日（ちょうど 4 週）で平均すると 0。日次共変量の時間別平均は全時間で同じ値（系列レベルの情報）。
- mask は重みとしてだけ使い、特徴量としては入れない。欠品の情報は ch1 の平均（欠品率）を通してだけ入る。

### 3.1 中心化・直交制約の接続箇所

```text
x ─┬─ GlobalEncoder ─ z_g ─ global_head ─ g ───────────────────────────┐
   ├─ DayEncoder ──── z_d ─ day_head ──── a ─ 日方向に平均を引く ──────┤
   ├─ HourEncoder ─── z_h ─ hour_head ─── c ─ 時間方向に平均を引く ────┼─ + ─ r_hat
   └─ (z_d, z_h) ─ InteractionEncoder ─ z_u ─ interaction_head ─ u     │
                                     └─ 日方向・時間方向の両方で平均を引く ┘
   直交ペナルティ: cov(z_g, z_d), cov(z_g, z_h), cov(z_d, z_h)  ← 潜在側
```

- **中心化（ハード制約）**: head の出力の後で、出力成分に対して行う（[residual_models.py:298](../../src/decoupled_ts/residual_models.py)）。
  - $a$ は日方向、$c$ は時間方向に平均を引く。
  - $u$ は日方向、続いて時間方向に平均を引く（二重中心化として厳密）。
  - $g$ は中心化せず、平均をすべて受け持つ。
  - 平均は mask なしで全セルから取る（§0 #4）。
  - ソフトな中心化ペナルティ（`component_constraint_loss`）は `component_constraint_weight = 0` で不使用。
- **直交制約（ソフト）**: `covariance_penalty`（[retail_models.py](../../src/decoupled_ts/retail_models.py)）。
  - $z_g$ と、日・時間で平均した $z_d$、$z_h$ の 3 ペアについて、バッチ内の相互共分散行列の二乗平均にペナルティをかける。
  - 重み `decouple_weight = 0.01`。
  - 潜在ベクトルにかけるもので、出力成分にはかけない。$z_u$ は対象外。
- **損失**: 観測セルでの残差の L1（MAE）+ 0.01 × 直交ペナルティ。bias 系ペナルティ・swap 正則化はいずれも重み 0 / 無効。

## 4. 学習設定

2-Exp-40 の設定（[configs/2-Exp-40_jima_main_results_freshretailnet.json](../../configs/2-Exp-40_jima_main_results_freshretailnet.json)）。
本番 10 run（dim10/dim4 × 5 seed）が保存した config は、出力先以外すべてこのファイルと一致する。

| 項目 | 値 | 実装 |
|---|---|---|
| データ | train 6000 / valid 1500 / test 1500 系列（`validation_source: train_holdout`） | §1.2 |
| Optimizer | AdamW、lr 1e-3、weight decay 1e-4 | [residual_experiments.py:1393](../../src/decoupled_ts/residual_experiments.py) |
| 学習率スケジューラ | なし（lr 一定） | — |
| バッチサイズ | 128（train は毎 epoch シャッフル） | `make_loader`（[train.py:50](../../src/decoupled_ts/train.py)） |
| 勾配クリップ | L2 ノルム 1.0（`clip_grad_norm_`） | [residual_experiments.py:378](../../src/decoupled_ts/residual_experiments.py) |
| 混合精度 | AMP 有効（CUDA のとき） | `autocast_context` |
| epoch | 最大 60 | — |
| early stopping | `selection_metric = valid_loss_residual_reconstruction`（validation の観測セル L1）が 8 epoch 改善しなければ停止（`min_delta = 0`） | [residual_experiments.py:1409](../../src/decoupled_ts/residual_experiments.py) |
| 評価に使う重み | validation 損失が最良の epoch のチェックポイントを読み戻して test を評価 | 同上 |
| Dropout | 0.1（出力 head のみ。エンコーダには無い） | §3 |
| 損失 | 観測セルの残差 L1 + 0.01 × 潜在の共分散ペナルティ。他の正則化（bias 系・swap・中心化ペナルティ）は 0 / 無効 | §3.1 |
| seed | 17, 23, 31, 47, 59。`reset_seed_per_variant: true` で variant ごとに `random` / `numpy` / `torch` の seed を戻す | `seed_everything` |
| 決定性 | cuDNN の決定論モードは設定していない（GPU では同じ seed でも完全には再現しない可能性がある） | — |
| DataLoader | `num_workers = 2`、`pin_memory = true` | — |

calibration（`output_decomp_centered_calibrated` のみ。学習後の処理で、学習自体は `output_decomp_centered` と同じ）:

- `mode: validation_mae_grid`（[residual_experiments.py:565](../../src/decoupled_ts/residual_experiments.py)）。
- validation の観測セルで $\hat r' = \alpha \hat r + \beta$ の MAE が最小になる $\alpha$ を探す。候補は 0.0〜1.2（0.1 刻み）。$\beta$ は各 $\alpha$ での誤差の中央値。
- 選んだ $(\alpha, \beta)$ を test に適用し、validation の |残差| の 99.5% 分位点で $\hat r'$ をクリップする。

## 5. 確認方法

- パラメータ数: `OutputDecompositionResidualModel(13, 28, 24, 160, ...)` を生成して `numel` を合計した。
- 学習設定: 上記 config と、本番 10 run の `dim*_seed_*_config.json` を項目ごとに比較した。
- 値域・NaN・観測率・系列の重複・曜日の位相: 上記キャッシュの `x`, `mask`, `static_ids` を直接集計した。
  系列の重複は `static_ids` の (`store_id`, `product_id`) で照合した。

# 2-Exp-59: 時刻表現（なし / 整数 / sin・cos）と日エンコーダ構造（MLP / GRU）の分離

作成日: 2026-11-30
関連: [2-Exp-45_day_hour_encoder_architecture.md](2-Exp-45_day_hour_encoder_architecture.md)（日軸の GRU vs MLP）、
[2-Exp-58_calendar_weekday_feature.md](2-Exp-58_calendar_weekday_feature.md)（暦の曜日への修正）、
[2-Exp-40_jima_main_results.md](2-Exp-40_jima_main_results.md)（主結果の設定）

## 背景

### これまでの結果

- **2-Exp-45**: 日軸の GRU は位置ごとの MLP に勝たなかった（`day_mlp_hour_mlp` 0.04780 vs GRU 0.04828）。
  パラメータ数を GRU に揃えた `mlp_wide` は GRU と同等で、差は再帰ではなく容量によるものだった。
  時間帯軸は MLP で足りる。
- **2-Exp-58**: 曜日特徴を窓内日番号から暦の曜日（`weekday_source: "calendar"`）に直しても、
  主結果の変化は seed 間 SD 以内だった。

残る問いは、**sin/cos の周期的な表現そのものに意味があるか**である。
これは GRU か MLP かとは別の軸で、2-Exp-45 は sin/cos を固定したまま構造だけを比べていた。
本実験は時刻表現 3 水準 × 日エンコーダ 2 水準を同じ条件で回し、両者の効果を分ける。

### 実装上の事実: 軸エンコーダが受け取る時刻情報

入力 13 チャネルのうち ch9・ch10 が時間帯の sin/cos、ch11・ch12 が曜日の sin/cos である。
`OutputDecompositionResidualModel` の 3 つのエンコーダは、セルの値を直接は見ない。

- `AxisEncoder`（`DayEncoder` / `HourEncoder`）が見るのは `axis_marginal_stats`、つまり
  **もう一方の軸で平均・標準偏差をとった値**だけである。
- `GlobalEncoder` が見るのは全セルの平均・標準偏差だけである。
- `InteractionEncoder` は `z_day` と `z_hour` しか受け取らない。

時刻チャネルの mask は常に 1（未来日マスクは ch0・ch1 だけ）なので、集約は全セルで厳密に行われる。結果は次のとおり。

| エンコーダ | 集約する軸 | 時間帯チャネル（ch9・ch10） | 曜日チャネル（ch11・ch12） |
|---|---|---|---|
| `HourEncoder` | 日（28 日） | 時間帯ごとに異なる値として届く | 28 日 = 4 週分の平均なので、**sin/cos は厳密に 0**（float32 で ~1e-8）。SD も全時間帯で同じ値 |
| `DayEncoder` | 時間帯（24 時間） | 24 時間分の平均なので、**sin/cos は厳密に 0**。SD も全日で同じ値 | 日ごとに異なる値として届く |
| `GlobalEncoder` | 日 × 時間帯 | 定数 | 定数 |

つまり **`HourEncoder` が受け取るのは時間帯の位相だけで、曜日は 4 週の平均で 0 に消える。
`DayEncoder` が受け取るのは曜日だけで、時間帯の sin/cos は 24 時間の平均で 0 に消える。
`GlobalEncoder` はどちらも受け取らない**。
整数表現でも同じことが起きる（平均が 0 ではなく 0.5 になるだけで、軸の中では定数）。
したがって本実験で効きうる経路は「`HourEncoder` に時間帯の位置を教えること」と
「`DayEncoder` に曜日を教えること」の 2 本だけである。
この事実は `tests/test_time_encoding.py::CrossAxisTimeFeatureTest` で 3 表現すべてについて確認している。

もう 1 点、エンコーダが位置ごと（`mlp`）の場合、時刻チャネルがなければ、ある時間帯・日を
他と区別する手がかりは、その位置の売上残差・欠品・日次共変量の統計量だけになる。
窓内再構成ではその日・その時間帯の残差の平均そのものが入力にあるので、位置情報はほぼ冗長と予想できる。
未来日（窓末尾 2 日の売上・欠品を隠す）では、隠した日の ch0・ch1 の平均は 0 になり、
日成分は日次共変量と曜日だけから作ることになる。GRU は前の日からの文脈を持つので、
曜日がなくても位置の手がかりを持ちうる。

## 実装（本 PR に含むコード変更）

- `dataset.time_encoding` を追加した（`src/decoupled_ts/data.py` の `_time_features` / `frame_to_examples`）。
  - `"sincos"`（既定）: 従来どおり `[hour_sin, hour_cos, dow_sin, dow_cos]`。既定時の計算は旧実装とビット単位で同一。
  - `"integer"`: `[hour/23, 0, dow/6, 0]`。時間帯・曜日の位置を [0, 1] に線形に写し、cos の枠は 0 で埋める。
  - `"none"`: 4 チャネルとも 0。
  - チャネル数を変えないので、モデルの入力幅とパラメータ数は 3 表現で同じになる。
    定数 0 のチャネルは第 1 層に定数（平均 0、SD 項 `sqrt(1e-6)`）を入れるだけでバイアスと区別できないため、
    チャネルを落とすことと関数として同値である。
    初期化の乱数列も変わらないので、seed ごとの対応ありの比較の雑音が減る。
  - 曜日は `weekday_source` に従う（本実験は全条件で `calendar`）。
- キャッシュ名: 既定以外のときだけ末尾に `_tint` / `_tnone` を付ける（`_wcal` と同じ方式）。既定時のパスは変わらない。
- テスト `tests/test_time_encoding.py`:
  - 既定と `sincos` が旧実装のコピーとビット単位で一致すること。
  - `integer` / `none` の値と、時刻チャネル以外（売上・欠品・共変量・mask）が変わらないこと。
  - キャッシュ名が既定では変わらず、既定以外でだけタグが付くこと。
  - 上の「軸エンコーダが受け取る時刻情報」の表（集約後に、他軸の時刻チャネルが軸の中で定数になること）。
- smoke で作ったキャッシュ（eval 100 系列、train 300 系列）を既存の `_wcal` キャッシュと突き合わせ、
  ch9〜12 以外のテンソル（x の他チャネル・mask・static_ids・target・subgroup）が完全に一致することを確認した。
  `integer` の ch11 は sin/cos から逆算した曜日 / 6 と一致し、0 日目は train で木曜（3）、test で水曜（2）だった。

## 目的と仮説

1. 窓内再構成と未来日の両方で、時刻表現（なし / 整数 / sin・cos）の効果を、日エンコーダ構造（MLP / GRU）の効果から分けて測る。
2. 「sin/cos の周期性」が効くのか（整数 vs sin/cos）、「位置情報があること」が効くのか（なし vs あり）を区別する。

- **H1（窓内では時刻表現は効かない）**: 窓内では軸エンコーダがその軸位置の残差平均を直接読むので、
  時刻チャネルは冗長である。MLP・GRU のどちらでも、`none` と `integer` は `sincos` と差がない。
- **H2（窓内の構造比較は時刻表現に依らない）**: 2-Exp-45 の結論（日軸 MLP は GRU に劣らない）が 3 表現すべてで保たれる。
  GRU − MLP の符号は表現によって反転しない。
- **H3（未来日では、MLP は曜日を必要とする）**: 隠した日の日成分を作る手がかりが共変量と曜日だけになるので、
  MLP では `none` が `sincos` より悪い。
- **H4（未来日では、GRU は時刻表現への依存が小さい）**: GRU は前の日の文脈から位置を補えるので、
  `none` − `sincos` の悪化幅は MLP より GRU の方が小さい（交互作用）。
- **H5（周期性そのものは効かない）**: 曜日 7 値・時間帯 24 値はどちらも離散なので、
  [0, 1] の整数表現でも MLP は同じ写像を作れる。全条件で `integer` ≈ `sincos`。

H3・H4 は予想の確度が低い。曜日の情報の大部分（週末・祝日）は `holiday_flag` にも入っており（2-Exp-58）、
未来日の曜日特徴の寄与がもともと小さい可能性がある。

## 実験条件

2-Exp-58 の calendar 設定（= 2-Exp-40 dim10、`weekday_source: "calendar"`）を基礎とする。

- dataset: FreshRetailNet、train/valid/test = 6000/1500/1500、`validation_source: train_holdout`、`weekday_source: calendar`
- residual: `series_mean`、target `baseline_residual`
- model: hidden 160、dims 10/10/10/8、dropout 0.1、hour encoder は全条件 `mlp`
- loss: `decouple_weight` 0.01
- train: epochs 上限 60、`early_stopping_patience: 8`、lr 1e-3、batch 128、AMP、`reset_seed_per_variant: true`
- seeds: 17, 23, 31, 47, 59
- calibration / swap / probes: 無効

| 因子 | 水準 |
|---|---|
| 時刻表現（scenario、`dataset.time_encoding`） | `none` / `integer` / `sincos` |
| 日エンコーダ（variant、`day_encoder`） | `centered_day_mlp`（`mlp`）/ `centered_day_gru`（`gru`、2-Exp-58 の `output_decomp_centered` と同一） |
| 健全性の対照（variant） | `empirical_anova_main_effects`（入力の時刻チャネルを使わない） |

variant はすべて `output_decomposition`、`center_components: true`、`use_interaction: true`。

| config | 設定 |
|---|---|
| [configs/2-Exp-59_time_encoding_freshretailnet.json](../configs/2-Exp-59_time_encoding_freshretailnet.json) | 窓内再構成 |
| [configs/2-Exp-59_time_encoding_future_freshretailnet.json](../configs/2-Exp-59_time_encoding_future_freshretailnet.json) | 未来日（`future_mask_days: 2`、`future_mask_channels: [0, 1]`） |
| [configs/2-Exp-59_time_encoding_smoke.json](../configs/2-Exp-59_time_encoding_smoke.json) | smoke（200/100/100 系列、未来日、2 epoch、CPU） |

合計 run 数: 2 設定 × 3 表現 × 5 seed × 3 variant = 90（うち NN は 60）。

## 評価指標

| 指標 | 用途 |
|---|---|
| `corrected_cell_mae`（窓内） | 主指標（H1・H2・H5） |
| `future_corrected_cell_mae`（未来日） | 主指標（H3・H4・H5） |
| `context_corrected_cell_mae`（未来日） | 隠していない日の精度。悪化が未来日だけに出るかの確認 |
| `corrected_cell_wape` / `high_residual_top10_corrected_mae` / `corrected_cell_bias` | 補助 |
| `hour_component_residual_profile_corr` / `diag_day_relative_amplitude` / `diag_hour_relative_amplitude` | 成分の形が表現で変わるか（補助） |
| `best_epoch` / `stopped_epoch` | 収束の確認 |

差はすべて seed ごとの paired 差で見る。対比は次の 4 つ。

| 対比 | 定義（主指標、seed ごと） | 対応する仮説 |
|---|---|---|
| 位置情報の有無 | `none` − `sincos`（MLP / GRU それぞれ） | H1・H3 |
| 周期性 | `integer` − `sincos`（MLP / GRU それぞれ） | H1・H5 |
| 構造 | `gru` − `mlp`（表現ごと） | H2 |
| 交互作用 | (`none` − `sincos`)\_MLP − (`none` − `sincos`)\_GRU | H4 |

## 事前に定める成功条件・分岐

記号: 対比の paired 差の 5 seed 平均を $\bar\Delta$、基準セルの seed 間 SD を $s$ とする。基準セルは、表現の対比では同じエンコーダの `sincos`、
構造の対比では同じ表現の `mlp`、交互作用の対比では MLP の `sincos` とする。
各対比は次の 3 つのどれかに判定する。

- **効果あり**: 5 seed 中 4 以上で符号が揃い、かつ $|\bar\Delta| > s$。
- **効果なし**: $|\bar\Delta| \le s$、かつ符号の揃いが 5 seed 中 3 以下。
- **判定保留**: 上のどちらでもない（符号は揃うが小さい、または大きいが符号が揃わない）。

補助として seed 単位の bootstrap（10,000 回）95% CI を併記するが、判定には使わない。

1. **健全性**: `empirical_anova_main_effects` の全指標が 3 表現で完全に一致する（差 < 1e-9）。
   一致しなければ実装を疑い、結果を解釈しない。
2. **再現性**: `sincos` × `centered_day_gru` が 2-Exp-58 の calendar `output_decomp_centered` と、
   窓内・未来日とも全 seed で `corrected_cell_mae` / `future_corrected_cell_mae` が 1e-6 以内で一致し、
   best / stopped epoch も一致する。外れる場合はコード差分（`data.py` の既定経路）を疑う。
3. **H1**: 窓内で `none` − `sincos` と `integer` − `sincos` が MLP・GRU とも「効果なし」なら支持する。
   - 支持 → 「窓内の主結果では、時刻チャネルは表現によらず冗長である」と書く。sin/cos を設計の根拠として主張しない。
   - いずれかが「効果あり」（悪化）→ その表現・エンコーダでは位置情報が使われている。どちらの軸が効いているかは本実験では分けられないので、
     時間帯だけ / 曜日だけを落とす追加 ablation を後続実験として提案する。
4. **H2**: 窓内の `gru` − `mlp` が 3 表現とも「効果なし」または「MLP が良い」で、符号が表現によって反転しなければ支持する。
   - 支持 → 2-Exp-45 の結論（日軸 MLP で足りる）は時刻表現に依らない。
   - `none` でだけ GRU が「効果あり」で良い → GRU の利点は位置情報の代替である、と書く。
5. **H3**: 未来日の MLP で `none` − `sincos` が「効果あり」（正）なら支持する。
   - 支持 → 未来日の日成分は曜日特徴を使っている。
   - 「効果なし」→ 未来日でも曜日の情報は共変量（`holiday_flag`）で足りている。
6. **H4**: 未来日で、交互作用の対比が「効果あり」（正、MLP の方が悪化が大きい）なら支持する。
   - 支持 → 未来日での GRU の役割は「位置情報の代替」と書ける。
   - 「効果なし」→ 構造と時刻表現は未来日でも独立に効く（または両方効かない）。
7. **H5**: `integer` − `sincos` が 2 設定 × 2 エンコーダの全 4 条件で「効果なし」なら支持する。
   - 支持 → 「sin/cos の周期性そのものに意味はなく、位置が区別できれば十分」と書く。
   - いずれかで `integer` が「効果あり」で悪い → 周期性（Sun と Mon、23 時と 0 時が近いこと）に意味がある条件として報告する。

## 実行方法

smoke（ローカル CPU、200/100/100 系列、未来日設定、2 epoch、seed 17）:

```bash
uv run decoupled-ts residual-sweep --config configs/2-Exp-59_time_encoding_smoke.json
```

本番（ローカル GPU、順に実行。初回は `integer` / `none` のフルスケールキャッシュを作る）:

```bash
uv run decoupled-ts residual-sweep --config configs/2-Exp-59_time_encoding_freshretailnet.json
uv run decoupled-ts residual-sweep --config configs/2-Exp-59_time_encoding_future_freshretailnet.json
uv run python scripts/analyze_2_exp_59_time_encoding.py
```

## 出力

```text
runs/2-Exp-59_time_encoding_freshretailnet/
  {none,integer,sincos}/seed_{17,23,31,47,59}/{3 variants}/
  all_results.csv / aggregate.csv / summary.json
runs/2-Exp-59_time_encoding_future_freshretailnet/
  {none,integer,sincos}/seed_*/{3 variants}/ ...
figures/2-Exp-59/
  all_results_in_window.csv / all_results_future.csv / contrasts.json
```

`runs/` は git 管理外なので、判定に使う CSV を `figures/2-Exp-59/` に複製して記録する。

## 解釈上の制約

- 時刻チャネルの 4 枠は時間帯 2 枠と曜日 2 枠をまとめて切り替える。どちらの軸の表現が効いたかは、
  背景の表から「`HourEncoder` には時間帯だけ、`DayEncoder` には曜日だけ」と推論できるが、直接は分けていない。
- 整数表現は cos の枠を 0 で埋めた 1 次元表現である。「2 次元の非周期表現」や one-hot は比較していない。
- 未来日の train / valid と test では窓の日付が異なり（2-Exp-58）、隠した 2 日は train・valid で火・水曜、
  test で月・火曜になる。曜日の効果はこの「学習時に隠した日として見ていない曜日」への外挿を含む。

## smoke 確認

2026-11-30 にローカル CPU で smoke（FreshRetailNet 200/100/100 系列、未来日設定、2 epoch、seed 17）を
実行し、3 表現 × 3 variant が完走した（約 50 秒）。
`integer` / `none` のキャッシュ（`*_wcal_tint.pt` / `*_wcal_tnone.pt`）が新規に作られ、`sincos` は
2-Exp-58 の `*_wcal.pt` をそのまま読んだ。`empirical_anova_main_effects` は 3 表現で全指標が一致し、
`param_count` は表現によらず MLP 5,994・GRU 12,330（smoke の hidden 32）で同じだった。

## 本番結果

2026-11-30 にローカル GPU（RTX 5060 Ti）で窓内 45 run・未来日 45 run を実行し、すべて完走した
（窓内 約 20 分、未来日 約 21 分。`integer` / `none` のフルスケールキャッシュ作成を含む）。
成功条件は本番前のコミット（`4a38145`）で固定した。
集計は `scripts/analyze_2_exp_59_time_encoding.py`、数値は [figures/2-Exp-59/contrasts.json](../figures/2-Exp-59/contrasts.json)、
run ごとの値は `figures/2-Exp-59/all_results_{in_window,future}.csv`。
表の値は 5 seed の平均 ± SD。差は seed ごとの paired 差の平均 ± SD で、「正/負」は差が正・負だった seed 数。

### 健全性と再現性（成功条件 1・2）

- **健全性: 満たした。** `empirical_anova_main_effects` は窓内・未来日とも、全指標で 3 表現が完全に一致した（差の最大絶対値 0）。
- **再現性: 満たした。** `sincos` × `centered_day_gru` は 2-Exp-58 の calendar `output_decomp_centered` と、
  窓内・未来日とも全 seed で `corrected_cell_mae` / `future_corrected_cell_mae` / best epoch / stopped epoch が
  完全に一致した（差 0）。`time_encoding` の既定経路は旧実装と同じ入力を作っている。

### 窓内再構成（`corrected_cell_mae`）

| 時刻表現 | `centered_day_mlp` | `centered_day_gru` |
|---|---:|---:|
| `none` | 0.04803 ± 0.00091 | 0.04818 ± 0.00046 |
| `integer` | 0.04826 ± 0.00088 | 0.04914 ± 0.00152 |
| `sincos` | **0.04798 ± 0.00043** | 0.04859 ± 0.00102 |

経験的 ANOVA は 0.05443。

| 対比 | 平均差 ± SD | 基準 SD | 正/負 | bootstrap 95% CI | 判定 |
|---|---:|---:|---:|---:|---|
| `none` − `sincos`（MLP） | +0.00004 ± 0.00116 | 0.00043 | 3/2 | [−0.00083, +0.00092] | 効果なし |
| `integer` − `sincos`（MLP） | +0.00028 ± 0.00093 | 0.00043 | 3/2 | [−0.00044, +0.00100] | 効果なし |
| `none` − `sincos`（GRU） | −0.00040 ± 0.00134 | 0.00102 | 2/3 | [−0.00160, +0.00041] | 効果なし |
| `integer` − `sincos`（GRU） | +0.00055 ± 0.00215 | 0.00102 | 3/2 | [−0.00121, +0.00220] | 効果なし |
| GRU − MLP（`none`） | +0.00016 ± 0.00112 | 0.00091 | 3/2 | [−0.00062, +0.00109] | 効果なし |
| GRU − MLP（`integer`） | +0.00088 ± 0.00120 | 0.00088 | 4/1 | [−0.00013, +0.00180] | 判定保留 |
| GRU − MLP（`sincos`） | +0.00061 ± 0.00082 | 0.00043 | 4/1 | [+0.00002, +0.00131] | 効果あり（MLP が良い） |
| 交互作用（`none` − `sincos` の MLP − GRU） | +0.00045 ± 0.00139 | 0.00043 | 3/2 | [−0.00065, +0.00146] | 判定保留 |

GRU − MLP（`integer`）の保留は境界上である（$|\bar\Delta|$ = 0.000878、$s$ = 0.000882）。
交互作用の保留は、平均は $s$ を超えるが符号が 3/2 にしか揃わないためである。

補助指標（`corrected_cell_wape`、`high_residual_top10_corrected_mae`、`hour_component_residual_profile_corr`）も、
表現の違いでは seed SD を超えて動かなかった（hour 成分と実測時間帯プロファイルの相関は全条件で 0.991〜0.997）。
`diag_*_relative_amplitude` はデータ側の診断量なので、全条件で同じ値になる。

### 未来日（`future_corrected_cell_mae`）

| 時刻表現 | `centered_day_mlp` | `centered_day_gru` |
|---|---:|---:|
| `none` | 0.05512 ± 0.00073 | **0.05427 ± 0.00062** |
| `integer` | 0.05618 ± 0.00118 | 0.05441 ± 0.00068 |
| `sincos` | 0.05615 ± 0.00136 | 0.05438 ± 0.00067 |

経験的 ANOVA は 0.05829、baseline は 0.07188（2-Exp-58）。

| 対比 | 平均差 ± SD | 基準 SD | 正/負 | bootstrap 95% CI | 判定 |
|---|---:|---:|---:|---:|---|
| `none` − `sincos`（MLP） | −0.00103 ± 0.00163 | 0.00136 | 2/3 | [−0.00232, +0.00025] | 効果なし |
| `integer` − `sincos`（MLP） | +0.00003 ± 0.00244 | 0.00136 | 2/3 | [−0.00186, +0.00191] | 効果なし |
| `none` − `sincos`（GRU） | −0.00011 ± 0.00065 | 0.00067 | 2/3 | [−0.00059, +0.00041] | 効果なし |
| `integer` − `sincos`（GRU） | +0.00003 ± 0.00101 | 0.00067 | 3/2 | [−0.00078, +0.00071] | 効果なし |
| GRU − MLP（`none`） | −0.00085 ± 0.00093 | 0.00073 | 2/3 | [−0.00155, −0.00012] | 判定保留 |
| GRU − MLP（`integer`） | −0.00177 ± 0.00157 | 0.00118 | 1/4 | [−0.00297, −0.00058] | 効果あり（GRU が良い） |
| GRU − MLP（`sincos`） | −0.00177 ± 0.00129 | 0.00136 | 0/5 | [−0.00281, −0.00081] | 効果あり（GRU が良い） |
| 交互作用（`none` − `sincos` の MLP − GRU） | −0.00092 ± 0.00218 | 0.00136 | 3/2 | [−0.00268, +0.00074] | 効果なし |

MLP の `none` − `sincos` の seed ごとの差は −0.00251 / −0.00293 / −0.00073 / +0.00056 / +0.00044（seed 17, 23, 31, 47, 59）で、
悪化ではなく、seed 17・23 では大きく改善した。
GRU − MLP（`none`）の保留は、平均は $s$ を超えるが符号が 3/5 にしか揃わないためである（CI は 0 を含まない）。

隠していない日（context）の MAE は全条件 0.0479〜0.0485 で、表現・構造による差は seed SD 以内だった。
未来日の差は、隠した日にだけ出ている。

### 仮説の判定

| 仮説 | 判定 | 根拠 |
|---|---|---|
| H1（窓内では時刻表現は効かない） | **支持** | 窓内の表現対比 4 つがすべて「効果なし」 |
| H2（窓内の構造比較は表現に依らない） | **支持**（`integer` は境界上の保留） | GRU − MLP は 3 表現とも平均が正（MLP が良いか同等）で、符号は反転しない。`sincos` では MLP が「効果あり」で良く、`integer` は境界上（MLP 寄り 4/1）、`none` は効果なし。GRU が良い条件はない |
| H3（未来日では MLP は曜日を必要とする） | **支持されない** | MLP の `none` − `sincos` は「効果なし」で、平均の向きはむしろ `none` が良い（−0.00103） |
| H4（未来日では GRU の方が表現への依存が小さい） | **支持されない** | 交互作用は「効果なし」。MLP も時刻表現に依存していないので、依存の大小の差が出ようがない |
| H5（周期性そのものは効かない） | **支持** | `integer` − `sincos` は 2 設定 × 2 エンコーダの 4 条件すべてで「効果なし」（平均差 +0.00003〜+0.00055） |

### 収束（参考）

patience で止まらず上限 60 epoch に達した NN run は、窓内 7/30、未来日 6/30 だった。
どちらの設定でも 6 セル中 5 セルに散らばっており（窓内は sincos × GRU の 3 本が最多、未来日は none × GRU の 2 本が最多）、
best epoch の平均は全セル 31〜44 で、セル間の差は seed SD（10〜20 epoch）の範囲内だった。
特定のセルだけが学習不足で大きく不利になっている様子はない。ただし窓内 sincos × GRU の上限到達 3 本は best epoch が 55〜60 で、
まだ改善が続いていた可能性がある。窓内の GRU − MLP（`sincos`）の「MLP が良い」は、この留保つきで読む。

## 結論

1. **sin/cos の周期表現そのものに意味はない。** 時刻チャネルを整数（[0, 1] の位置）にしても、
   すべて 0 にしても、窓内・未来日、MLP・GRU のどの条件でも、主指標の変化は seed 間のばらつきの範囲に収まった。
   背景で述べた構造（各軸エンコーダは自分の軸の時刻しか受け取らず、その軸位置の残差平均を直接読む）から、
   時刻チャネルは窓内ではほぼ冗長であり、それが実測でも確かめられた。
2. **未来日でも、隠した日の日成分は曜日特徴に頼っていない。** 予想（H3）に反し、MLP から時刻チャネルを外しても悪化せず、
   むしろ平均では良くなった。曜日の情報は `holiday_flag` などの日次共変量で足りている、という 2-Exp-58 の見立てと整合する。
3. **日エンコーダの構造の効果は、時刻表現とは独立で、設定によって向きが逆になる。**
   - 窓内: MLP が GRU より良いか同等（sin/cos で +0.00061、4/5 seed）。2-Exp-45 の「日軸は MLP で足りる」は
     暦の曜日・全表現の下でも保たれる。
   - 未来日: GRU が MLP より良い（sin/cos・整数で −0.00177、4〜5/5 seed）。この GRU の優位は時刻チャネルを外しても方向が残る
     （`none` で −0.00085、CI は 0 を含まない）ので、GRU が位置情報の代わりをしているからではない。
     隠した日の売上が見えない状態で、GRU は前の日までの残差の水準を状態として持ち越せるが、位置ごとの MLP は
     その日の共変量しか見られない。この差が効いていると考えられる。
4. 主表（2-Exp-40 / 2-Exp-58）の sin/cos × GRU 構成は据え置いてよい。時刻表現を変えても順位・結論は変わらない。

### 原稿・発表への判断材料

- 「時刻を sin/cos で入れている理由」を問われたら、「表現は結果に効いていない。整数でも、時刻を入れなくても、
  seed 間のばらつきの範囲で同じ精度になる（2-Exp-59）。各軸のエンコーダは自軸の位置の残差統計量を直接読むので、
  時刻は補助的な入力にすぎない」と答えられる。sin/cos を設計の根拠として主張しない。
- 「GRU は必要か」には、「窓内では不要（MLP で同等以上、2-Exp-45・2-Exp-59）。
  ただし未来日（観測のない日の日成分を作る場合）では GRU が 4〜5/5 seed で良く、前の日からの文脈が効いている」と答えられる。
- 未来日の GRU の優位が再帰によるものか容量によるものかは、本実験では分けていない（2-Exp-45 の `mlp_wide` 対照を未来日では回していない）。
  ただし位置ごとの MLP は容量を増やしても他の日の情報を見られないので、容量だけで説明できる見込みは小さい。
  確かめるなら、未来日で `mlp_wide` を加える後続実験とする。

# 2-Exp-58: 曜日特徴を暦の曜日に修正したときの主結果への影響

作成日: 2026-11-29
関連: [2-Exp-40_jima_main_results.md](2-Exp-40_jima_main_results.md)（主結果の設定）、
[2-Exp-39_future_day_empirical_vs_nn.md](2-Exp-39_future_day_empirical_vs_nn.md)（未来日設定）、
[2-Exp-30_future_day_component.md](2-Exp-30_future_day_component.md)

## 背景: 曜日特徴の不具合

FreshRetailNet の入力 13 チャネルのうち ch11・ch12 は曜日の sin/cos である。
これまでの実装（`src/decoupled_ts/data.py` の `_time_features`）は、曜日を
**暦の曜日ではなく、履歴窓の中で何日目か（`i % 7`）** から作っていた。

```python
time_feats = [_time_features(i) for i in range(history_days)]   # i = 0..27
dow = day_index % 7
```

窓の開始日が違えば、同じ特徴値が別の曜日を指す。FreshRetailNet ではすべての系列が
同じ日付を持つ（train split は 2024-03-28〜06-25 の 90 日、全 50,000 系列で共通）ので、
ずれ方は split ごとに決まる。

| 用途 | 窓の日付 | 窓の 0 日目 | 旧特徴で 0 日目が指す位相 |
|---|---|---|---|
| train（0〜5999 系列）・valid（6000〜7499 系列） | 2024-03-28〜04-24（train split の 1〜28 日目） | 木曜 | 位相 0 |
| test（eval split に存在する先頭 1500 系列） | 2024-05-29〜06-25（train split の 63〜90 日目） | 水曜 | 位相 0 |

つまり旧特徴は、train と valid では暦の曜日を一定の対応で付け替えただけ（情報量は同じ）だが、
**test では 1 日ずれた曜日を指す**。学習した「位相 k = 木曜から k 日後」の対応が、
test では「水曜から k 日後」に適用される。valid は train と同じ日付なので、
モデル選択（early stopping）はこのずれを検知できない。

一方、日次共変量 `holiday_flag` は週末と祝日（例: 4/4〜4/6 の清明節）で 1 になり、
暦に沿っている。したがって曜日の情報の一部は、もともと `holiday_flag` 経由で正しく入っている。

## 実装（本 PR に含むコード変更）

- `dataset.weekday_source` を追加した（`src/decoupled_ts/data.py`）。
  - `"window_index"`（既定）: 旧挙動。既存の実験・キャッシュと完全互換。
  - `"calendar"`: `pd.to_datetime(dt).dt.dayofweek`（月曜 = 0）から sin/cos を作る。
- キャッシュ名: `calendar` のときだけ末尾に `_wcal` を付ける。既定時のパスは変えない。
- テスト `tests/test_weekday_features.py`: 開始日の違う 2 系列で、calendar では
  同じ日付の特徴が一致し、window_index では一致しないこと、ch11・ch12 以外は
  変わらないこと、キャッシュ名の互換性を確認する。
- 生成したキャッシュを旧キャッシュと突き合わせ、ch11・ch12 以外（売上・欠品・共変量・時刻・ID）が
  完全に一致することを確認した（eval 100 系列、train 300 系列）。
  calendar 版の 0 日目は train で木曜（sin = 0.434）、test で水曜（sin = 0.975）であり、上の表と一致する。

## 目的と仮説

曜日特徴の不具合が、JIMA 主結果（2-Exp-40 dim10）と未来日設定の結果をどれだけ歪めていたかを測る。

- **H1（窓内再構成ではほぼ影響なし）**: 窓内の設定では、日エンコーダはその日の残差そのものを
  入力に持つので、日効果を曜日特徴から作る必要がない。曜日の大部分は `holiday_flag` にも入っている。
  よって `output_decomp_centered` の corrected MAE の差は seed 間 SD 以内に収まる。
- **H2（未来日では calendar が改善しうる）**: 未来日（窓末尾 2 日の売上・欠品を隠す）では、
  日成分を共変量だけから作る必要があり、曜日特徴の重みが大きくなる。
  test で曜日が 1 日ずれると未来日の日成分が誤るので、calendar で
  `future_corrected_cell_mae` が改善する。
- **健全性**: `empirical_anova_main_effects` は曜日特徴を使わないので、2 scenario で完全に一致する。

## 実験条件

2-Exp-40 の dim10 主設定をそのまま基礎とする。

- dataset: FreshRetailNet、train/valid/test = 6000/1500/1500、`validation_source: train_holdout`
- residual: `series_mean`、target `baseline_residual`
- model: hidden 160、dims 10/10/10/8、dropout 0.1
- train: epochs 上限 60、`early_stopping_patience: 8`、lr 1e-3、batch 128、AMP
- seeds: 17, 23, 31, 47, 59

| scenario | `dataset.weekday_source` |
|---|---|
| `window_index` | 旧挙動（2-Exp-40 の再現） |
| `calendar` | 暦の曜日 |

| config | 設定 | variant |
|---|---|---|
| [configs/2-Exp-58_calendar_weekday_freshretailnet.json](../configs/2-Exp-58_calendar_weekday_freshretailnet.json) | 窓内再構成（2-Exp-40 と同一） | `empirical_anova_main_effects`, `output_decomp_no_center`, `output_decomp_centered`（主提案）, `output_decomp_centered_calibrated` |
| [configs/2-Exp-58_calendar_weekday_future_freshretailnet.json](../configs/2-Exp-58_calendar_weekday_future_freshretailnet.json) | 未来日（`future_mask_days: 2`、ch0・ch1 を隠す） | `empirical_anova_main_effects`, `output_decomp_no_center`, `output_decomp_centered` |

合計 run 数: 窓内 2 × 5 × 4 = 40、未来日 2 × 5 × 3 = 30。

未来日設定は 2-Exp-39（2000/500 系列、12〜30 epoch、validation は eval）ではなく、
主結果と同じフルスケール・train_holdout・early stopping の条件で回す。
したがって 2-Exp-39 の数値とは直接比較しない。

## 評価指標

| 指標 | 用途 |
|---|---|
| `corrected_cell_mae`（窓内） | H1 の主判定 |
| `future_corrected_cell_mae`（未来日） | H2 の主判定 |
| `corrected_cell_wape` / `high_residual_top10_corrected_mae` / `corrected_cell_bias` | 補助 |
| `calibrated_corrected_cell_mae` | 主表の calibration 行 |
| `best_epoch` / `stopped_epoch` | 収束の確認 |

差は seed ごとの paired 差（calendar − window_index）で見る。

## 事前に定める成功条件・分岐

1. **健全性**: `empirical_anova_main_effects` の全指標が 2 scenario で一致する（差 < 1e-9）。
   一致しなければ実装を疑い、結果を解釈しない。
2. **再現性**: `window_index` の窓内 `output_decomp_centered` が 2-Exp-40 dim10（corrected MAE
   0.04828 ± 0.00032）と seed SD の範囲で一致する。
3. **H1 の判定（窓内）**: centered の paired 差の平均を $\bar\Delta$、seed 間 SD を $s$ とする。
   - $|\bar\Delta| \le s$ かつ符号が 5 seed 中 3 以下でしか揃わない → **影響なし**。主表は据え置き、
     不具合は「修正済み・主結果への影響なし」と注記する。
   - calendar が 4/5 seed 以上で良く、$\bar\Delta < -s$ → **主表の差し替え候補**。
   - calendar が 4/5 seed 以上で悪い → 報告し、曜日特徴と `holiday_flag` の役割を追加で調べる。
4. **H2 の判定（未来日）**: 同じ基準を `future_corrected_cell_mae` に適用する。
   改善すれば、「未来日の日成分は共変量から作る」という主張（2-Exp-44 の考察）を
   calendar 版の数値で書き直す候補とする。

## 実行方法

smoke（ローカル CPU、200/100/100 系列、未来日設定、2 epoch）:

```bash
uv run decoupled-ts residual-sweep --config configs/2-Exp-58_calendar_weekday_smoke.json
```

本番（ローカル GPU）:

```bash
uv run decoupled-ts residual-sweep --config configs/2-Exp-58_calendar_weekday_freshretailnet.json
uv run decoupled-ts residual-sweep --config configs/2-Exp-58_calendar_weekday_future_freshretailnet.json
uv run python scripts/analyze_2_exp_58_calendar_weekday.py
```

calendar 版のキャッシュを作るには生データが必要（`uv run python scripts/prepare_freshretailnet.py --out data/freshretailnet`）。

## 出力

```text
runs/2-Exp-58_calendar_weekday_freshretailnet/
  {window_index,calendar}/seed_{17,23,31,47,59}/{4 variants}/
  all_results.csv / aggregate.csv / summary.json
runs/2-Exp-58_calendar_weekday_future_freshretailnet/
  {window_index,calendar}/seed_*/{3 variants}/ ...
figures/2-Exp-58/paired.json
```

## smoke 確認

2026-11-29 にローカル CPU で smoke（FreshRetailNet 200/100/100 系列、未来日設定、2 epoch、seed 17）を
実行し、2 scenario × 3 variant が完走した。calendar 版キャッシュ（`*_wcal.pt`）が新規に作られ、
window_index は従来と同じ命名（タグなし）のキャッシュを使うことを確認した。

## 本番結果

（本番実行後に追記する）

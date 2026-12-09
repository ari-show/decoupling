# 論文ポジショニングマップ（暫定版）

作成日: 2026-12-08
関連: [references.md](references.md)、[paper_map_direct_vs_residual.md](paper_map_direct_vs_residual.md)、[anova_output_constraint_prior_work.md](anova_output_constraint_prior_work.md)

位置は定性的な判定であり、測定値ではない。再現実験と本文の精読が済むたびに更新する。

## 1. 軸の定義

| 軸 | 低い側 → 高い側 | 判定の目安 |
|---|---|---|
| 横: 予測・分解の対象 | 観測値そのもの → 基準値の残差 | 0.1 観測値 / 0.5 モデル内で決定論成分を除いた残差 / 0.85 外部の基準予測の残差 |
| 縦: 成分の識別の強さ | 分解なし → 識別制約つき分解 | 0.1 分解なし / 0.35 分けるが一意性の保証なし / 0.65 ペナルティや手続きで誘導 / 0.9 構成的に一意 |

```mermaid
quadrantChart
    title Positioning of related work (provisional)
    x-axis "Raw target" --> "Baseline residual"
    y-axis "No decomposition" --> "Identified decomposition"
    quadrant-1 "Identified residual decomposition"
    quadrant-2 "Identified decomposition"
    quadrant-3 "Decomposition or representation"
    quadrant-4 "Residual forecasting"
    "Mihara 2026": [0.88, 0.10]
    "GurAli 2016": [0.78, 0.18]
    "Ahnnaou 2026": [0.86, 0.24]
    "DLinear": [0.08, 0.28]
    "N-BEATS": [0.34, 0.34]
    "Tonekaboni 2022": [0.18, 0.40]
    "CoST": [0.06, 0.46]
    "HNAM": [0.30, 0.45]
    "MSTL": [0.14, 0.58]
    "Martens-Yau 2020": [0.10, 0.68]
    "Lengerich 2020": [0.18, 0.86]
    "ANOVA-TPNN": [0.08, 0.94]
    "Jimenez-Varon 2024": [0.50, 0.84]
    "Shang 2026": [0.56, 0.92]
    "This work": [0.88, 0.80]
```

右上に本研究だけがあるのは、この 2 軸と収録文献の範囲での話である。「そこが空白」という主張の根拠には使わない。

## 2. 特徴群ごとの分類

| 群 | 文献 | 分ける軸 | 学習 | 根拠にした範囲 | 再現 |
|---|---|---|---|---|---|
| A. 残差予測 | Gür Ali & Pınar 2016 | 分解しない | 回帰 + 情報共有 | 概要 | 未 |
| A | Mihara 2026 | 分解しない | NN + naive 結合、罰則 | 本文 | [実施済み](../../related-work/mihara-2026-naive-residual/README.md) |
| A | Ahnnaou et al. 2026 | 分解しない | SARIMAX + グラフ | 検索結果の要約のみ | 保留（本文未入手） |
| B. ANOVA × 時系列予測 | Jiménez-Varón et al. 2024 | 集団軸の ANOVA + 残差の FPCA | なし | 本文（再現時の記録） | 実施済み・未コミット |
| B | Shang & Jiménez-Varón 2026 | 同上 + 関数因子モデル | なし | 概要 | 未 |
| C. 識別できる加法分解 | Märtens & Yau 2020 | 潜在 × 共変量 | VAE、ペナルティ | 既存調査 | [実施済み](../../related-work/martens-yau-2020-neural-decomposition/README.md)（制約の入れ方のみ。VAE は対象外） |
| C | Lengerich et al. 2020 | 特徴量 | 事後の純化 | 既存調査 | 未 |
| C | Park et al. 2025 (ANOVA-TPNN) | 特徴量 | 構造で保証 | 既存調査 | 未 |
| D. 時系列の分解・分離表現 | Tonekaboni 2022 | local / global | VAE | 本研究の出発点 | 本研究内で比較済み |
| D | CoST、N-BEATS、DLinear | trend / season | NN | 書誌と概要 | 未定 |
| D | MSTL | trend / 多重季節 | なし | 概要 | 未 |
| E. 小売の加法分解 | HNAM、Boldi et al. 2019 | 共変量 | NN / 分位点加法 | 既存調査 | 未定 |

## 3. このマップから言えること

- **単独では主張できない**: 基準値の残差を予測する（A 群）、平均ゼロ・直交の制約を NN に入れる（C 群）、ANOVA 後の残差を時系列予測する（B 群）。
- **主張の候補（未確定）**: 強い基準値の残差を、系列・日・時間帯の構造軸で識別制約つきに分解したとき、どの成分が予測に効き、どのデータ条件で有効か。手法の新しさではなく、有効条件と限界を示す実証研究として組む。
- **数学上の注意**: 固定した線形射影では $P_k(y-b)=P_k(y)-P_k(b)$ なので、残差化と分解の順序そのものに差はない。差が出るとすれば、容量が有限な学習モデルの側である。

## 4. 仮説案と既存実験の対応

AI との対話で出た仮説案 H1〜H6 と、リポジトリの既存実験の対応。実験番号は既存の調査文書の記述に基づく対応づけで、各実験の結果は今回読み直していない。

| 仮説案 | 内容 | 関係する既存実験 |
|---|---|---|
| H1 | 支配的な基準成分がある | 未対応づけ |
| H2 | 基準成分が弱い成分の学習を阻害する | 基準成分の強さを動かす合成実験は未確認 |
| H3 | 残差化で復元が改善する | 2-Exp-41（残差 × 直接） |
| H4 | 構造制約で識別性が上がる | 2-Exp-41、2-Exp-22、2-Exp-50 |
| H5 | 分散への寄与と予測への寄与は違う | 2-Exp-44（分散寄与） |
| H6 | 有効性はデータ特性に依存する | 2-Exp-51、2-Exp-53 |

対話で提案された「残差化 × 制約」の 2×2 要因実験は、2-Exp-41 が予測指標について実施済みである。

## 5. 再現実験の計画

1 研究 = 1 ブランチ。置き場所と構成は `related-work/jimenez-varon-2024-hdfts` で決めた形（`related-work/<著者年-略称>/` に README、実装、config、結果）に合わせる。評価条件は FreshRetailNet-50K の未来日 7 日マスク、基準値と指標は `src/decoupled_ts` の既存実装を使う。

| 順 | ブランチ | 確かめること |
|---|---|---|
| 済 | `related-work/jimenez-varon-2024-hdfts` | 非学習の functional ANOVA + FPCA |
| 済 | `related-work/mihara-2026-naive-residual` | 残差結合と罰則だけで、提案手法の精度にどこまで届くか |
| 済 | `related-work/martens-yau-2020-neural-decomposition` | 最近傍の制約（積分ゼロのペナルティ）を本研究の軸に当てた場合 |
| 3 | `related-work/lengerich-2020-purification` | 制約なしで学習して事後に純化すれば足りるか |
| 4 | `related-work/park-2025-anova-tpnn` | 構造で保証する制約との差 |
| 5 | `related-work/gur-ali-pinar-2016-two-stage` | 小売の二段階残差予測との差 |
| 6 | `related-work/bandara-2025-mstl` | 非学習の多重季節分解との差 |
| 7 | `related-work/shang-2026-interpretable-fts` | B 群の後続手法の上乗せ |

C 群は表データや生成モデルの手法なので、時系列の軸への対応づけが本研究側の解釈になる。各 README に「論文からの意図的な差分」を必ず書く。

### 再現で分かったこと

| 研究 | 未来日 MAE | 参考 |
|---|---:|---|
| Mihara 2026（DLinear (b) + 罰則） | 0.05879 | 学習設定を変えた DLinear 単体は 0.05771 |
| 本研究 `output_decomp_centered` | 0.05719 | 2-Exp-52 |
| 本研究 `unified_single_decoder` | 0.05342 | 2-Exp-52 |

制約の入れ方（Märtens & Yau）: 本研究の軸では、構成的な中心化がペナルティ型（固定係数・乗数更新）より成分回復で良く、予測精度は同等かやや良かった。合成データで交互作用の相関は中心化 0.97、ペナルティ 0.3〜0.6、制約なし 0.18。ただし乗数の更新則は未調整で、強いペナルティの条件は学習不足の可能性がある。

共変量も分解も使わない線形モデルが、`output_decomp_centered` の約 1% 差まで届く。精度の優位は主張の中心にしにくい。

再現後、この文書の第 1 節の位置と第 2 節の「根拠にした範囲」「再現」を更新する。

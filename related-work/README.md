# Related Work Reproductions

類似研究を本研究のシナリオ（FreshRetailNet-50K、2-Exp-52 の未来日 7 日マスク）に当てはめた再現実験を、
研究ごとのディレクトリに置く。1 研究 = 1 ブランチ（`related-work/<著者年-略称>`）。

各ディレクトリの構成: `README.md`（論文の要約、対応づけ、結果、アーキテクチャ差）、手法の実装、`config.json`、`run_reproduction.py`、`results/`。
データ読み込み・基準値・指標は `src/decoupled_ts` の既存実装を呼び、評価条件を本研究と揃える。

| ディレクトリ | 論文 | 手法 | 要点 |
|---|---|---|---|
| [jimenez-varon-2024-hdfts](jimenez-varon-2024-hdfts/README.md) | Jiménez-Varón, Sun & Shang (2024), JCGS | 関数 ANOVA で決定論成分を除き、残差を FPCA + 時系列外挿 | 論文手法の最良は未来日 MAE 0.05899（改善率 21.2%）。FPCA + AR は決定論成分に上乗せにならず、提案手法 0.05719・統一モデル 0.05342 に届かない |
| [mihara-2026-naive-residual](mihara-2026-naive-residual/README.md) | Mihara (2026), 人工知能学会全国大会 | naive 予測と NN の残差結合 + 罰則 | 論文の傾向は再現。最良 0.05879 は提案手法 0.05719 に届かないが、DLinear 単体の設定次第で 0.05771 まで近づく |
| [martens-yau-2020-neural-decomposition](martens-yau-2020-neural-decomposition/README.md) | Märtens & Yau (2020), AISTATS | 出力成分への積分ゼロ制約（ペナルティ） | 中心化とペナルティで予測精度は同等。成分回復は中心化が明確に良い（合成データの交互作用 corr 0.97 対 0.3〜0.6） |

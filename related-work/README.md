# Related Work Reproductions

類似研究を本研究のシナリオ（FreshRetailNet-50K、2-Exp-52 の未来日 7 日マスク）に当てはめた再現実験を、
研究ごとのディレクトリに置く。1 研究 = 1 ブランチ（`related-work/<著者年-略称>`）。

各ディレクトリの構成: `README.md`（論文の要約、対応づけ、結果、アーキテクチャ差）、手法の実装、`config.json`、`run_reproduction.py`、`results/`。
データ読み込み・基準値・指標は `src/decoupled_ts` の既存実装を呼び、評価条件を本研究と揃える。

| ディレクトリ | 論文 | 手法 | 要点 |
|---|---|---|---|
| [jimenez-varon-2024-hdfts](jimenez-varon-2024-hdfts/README.md) | Jiménez-Varón, Sun & Shang (2024), JCGS | 関数 ANOVA で決定論成分を除き、残差を FPCA + 時系列外挿 | 論文手法の最良は未来日 MAE 0.05899（改善率 21.2%）。FPCA + AR は決定論成分に上乗せにならず、提案手法 0.05719・統一モデル 0.05342 に届かない |

# Experiment Documents

| Experiment ID | File | Summary |
|---|---|---|
| EXP-001 | [EXP-001_glr_freshretailnet_summary.md](EXP-001_glr_freshretailnet_summary.md) | 元論文寄りの local/global GLR 実験 |
| EXP-002 | [EXP-002_retail_multigrain_summary.md](EXP-002_retail_multigrain_summary.md) | 小売向け `z_global / z_day / z_hour / z_interaction` 分離実験 |
| EXP-003 | [EXP-003_hypothesis_validation_design.md](EXP-003_hypothesis_validation_design.md) | 多粒度分離仮説を検証するための実験設計 |
| EXP-004 | [EXP-004_to_EXP-007_next_experiment_design.md](EXP-004_to_EXP-007_next_experiment_design.md) | valid WAPE checkpoint と early stopping |
| EXP-005 | [EXP-004_to_EXP-007_next_experiment_design.md](EXP-004_to_EXP-007_next_experiment_design.md) | 30 epoch の synthetic / FreshRetailNet 本実験 |
| EXP-006 | [EXP-004_to_EXP-007_next_experiment_design.md](EXP-004_to_EXP-007_next_experiment_design.md) | naive baseline と proposed の比較可能性確認 |
| EXP-007 | [EXP-004_to_EXP-007_next_experiment_design.md](EXP-004_to_EXP-007_next_experiment_design.md) | 欠品重み、probe、hour heatmap |
| EXP-008 | [EXP-008_to_EXP-012_followup_experiment_plan.md](EXP-008_to_EXP-012_followup_experiment_plan.md) | FreshRetailNet の `same_hour_recent_mean` が強い理由の分析 |
| EXP-009 | [EXP-008_to_EXP-012_followup_experiment_plan.md](EXP-008_to_EXP-012_followup_experiment_plan.md) | 店舗×カテゴリ単位への集約 |
| EXP-010 | [EXP-008_to_EXP-012_followup_experiment_plan.md](EXP-008_to_EXP-012_followup_experiment_plan.md) | same-hour recent mean を residual baseline として組み込む |
| EXP-011 | [EXP-008_to_EXP-012_followup_experiment_plan.md](EXP-008_to_EXP-012_followup_experiment_plan.md) | naive baseline からの残差を予測対象にする |
| EXP-012 | [EXP-008_to_EXP-012_followup_experiment_plan.md](EXP-008_to_EXP-012_followup_experiment_plan.md) | weekday / holiday / discount / hour pattern 中心の probe 再設計 |
| 2-Exp-1 | [2-Exp-1_residual_diagnostics_design.md](2-Exp-1_residual_diagnostics_design.md) | 基準成分 `b` と残差 `r = y - b` の構造診断 |
| 2-Exp-2〜6 | [2-Exp-2_to_6_residual_representation_design.md](2-Exp-2_to_6_residual_representation_design.md) | 残差表現学習、再構成、probe、heatmap、`b + r_hat` 補正評価 |
| 2-Exp-7 | [2-Exp-7_swap_regularization_design.md](2-Exp-7_swap_regularization_design.md) | 反実仮想 swap 正則化あり/なしの分離性比較 |
| 2-Exp-8 | [2-Exp-8_structured_residual_synthetic_design.md](2-Exp-8_structured_residual_synthetic_design.md) | 真の residual 構造を持つ synthetic で仮説成立条件を検証 |
| 2-Exp-9 | [2-Exp-9_multiseed_and_subset_design.md](2-Exp-9_multiseed_and_subset_design.md) | `interaction_no_swap` / `interaction_with_swap` の複数 seed と FreshRetailNet subset 評価 |
| 2-Exp-10 | [2-Exp-10_factor_structured_subset_design.md](2-Exp-10_factor_structured_subset_design.md) | 因子別 subset、positive/leakage probe、targeted ablation による表現分離評価 |
| 2-Exp-11 | [2-Exp-11_output_decomposition_design.md](2-Exp-11_output_decomposition_design.md) | 出力成分を `global/day/hour/interaction` に分ける残差直交分解モデル |
| 2-Exp-12〜15 | [2-Exp-12_to_15_followup_design.md](2-Exp-12_to_15_followup_design.md) | FreshRetailNet subset 条件、bias 制御、synthetic 難易度、論文用最終比較 |
| 2-Exp-16 | [2-Exp-16_residual_target_sensitivity.md](2-Exp-16_residual_target_sensitivity.md) | FreshRetailNet の residual target 感度、再現性 subset、集約粒度の比較 |
| 2-Exp-17 | [2-Exp-17_freshretailnet_hour_component_validation.md](2-Exp-17_freshretailnet_hour_component_validation.md) | FreshRetailNet での `series_mean` 残差と hour 成分寄与の 5 seed 検証 |
| 2-Exp-18 | [2-Exp-18_calibration_shrinkage.md](2-Exp-18_calibration_shrinkage.md) | FreshRetailNet 残差補正の validation calibration と shrinkage |
| 2-Exp-19 | [2-Exp-19_bias_constrained_calibration.md](2-Exp-19_bias_constrained_calibration.md) | FreshRetailNet 残差補正における bias 制約つき calibration |
| 2-Exp-20 | [2-Exp-20_statistical_validation.md](2-Exp-20_statistical_validation.md) | FreshRetailNet 残差補正の seed-level paired bootstrap |
| 2-Exp-21 | [2-Exp-21_visualization.md](2-Exp-21_visualization.md) | FreshRetailNet 残差補正の hour profile と成功・失敗例の可視化 |
| 2-Exp-22 | [2-Exp-22_synthetic_difficulty_final.md](2-Exp-22_synthetic_difficulty_final.md) | Synthetic での成分回復と失敗条件の最終表 |
| 2-Exp-23 | [2-Exp-23_paper_tables.md](2-Exp-23_paper_tables.md) | 論文用 final table の自動集約 |
| 2-Exp-24 | [2-Exp-24_freshretailnet_scale_sensitivity.md](2-Exp-24_freshretailnet_scale_sensitivity.md) | FreshRetailNet の系列数感度確認 |
| 2-Exp-25 | [2-Exp-25_freshretailnet_block_robustness.md](2-Exp-25_freshretailnet_block_robustness.md) | FreshRetailNet の系列ブロック頑健性確認 |
| 2-Exp-26 | [2-Exp-26_global_local_to_four_factor_design.md](2-Exp-26_global_local_to_four_factor_design.md) | 元論文 `global/local` から 4 成分分割への橋渡し |
| 2-Exp-27 | [2-Exp-27_direct_vs_residual_bridge.md](2-Exp-27_direct_vs_residual_bridge.md) | direct target と residual target の最小比較 |
| 2-Exp-28 | [2-Exp-28_latent_vs_output_decomposition.md](2-Exp-28_latent_vs_output_decomposition.md) | latent split と 4変数への分解の直接比較 |
| 2-Exp-35 | [2-Exp-35_freshretailnet_component_tsne.md](2-Exp-35_freshretailnet_component_tsne.md) | FreshRetailNet-50K の推定hour成分をt-SNEと定量指標で検証 |
| 2-Exp-36 | [2-Exp-36_latent_dimension_sensitivity.md](2-Exp-36_latent_dimension_sensitivity.md) | 潜在次元 {2,4,8,16} と現行 10/10/10/8 の感度分析（JIMA-03） |
| 2-Exp-37 | [2-Exp-37_hyperparameter_sensitivity.md](2-Exp-37_hyperparameter_sensitivity.md) | 主結果条件の HP 感度と raw/calibration 寄与分離（JIMA-02 支援） |
| 2-Exp-38 | [2-Exp-38_empirical_vs_nn_epochs.md](2-Exp-38_empirical_vs_nn_epochs.md) | 経験的 ANOVA vs NN の窓内比較を学習量統制で再検証 |
| 2-Exp-39 | [2-Exp-39_future_day_empirical_vs_nn.md](2-Exp-39_future_day_empirical_vs_nn.md) | 実データ未来日での経験的 ANOVA vs NN（学習量統制・5 seed） |
| 2-Exp-40 | [2-Exp-40_jima_main_results.md](2-Exp-40_jima_main_results.md) | JIMA 主結果の確定（early stopping・フルスケール・主表 5 行） |
| 2-Exp-41 | [2-Exp-41_direct_vs_residual_output_decomp.md](2-Exp-41_direct_vs_residual_output_decomp.md) | 直接 y 予測版 output decomposition vs 残差版（分水嶺 A、H-A1） |
| 2-Exp-42 | [2-Exp-42_unified_architecture_ladder.md](2-Exp-42_unified_architecture_ladder.md) | 統一アーキテクチャ ladder: 共有 backbone / 1Enc+1Dec+射影の非劣性（分水嶺 B、H-B1） |
| 2-Exp-43 | [2-Exp-43_future_covariate_masking.md](2-Exp-43_future_covariate_masking.md) | 未来日評価で天候（実測値）を隠し、2-Exp-39/42 の未来日主張を先読みなしで再検証 |
| 2-Exp-44 | [2-Exp-44_component_interpretation.md](2-Exp-44_component_interpretation.md) | 主結果条件での成分解釈（分散寄与・bias 帰属・共変量応答・低ランク性） |
| 2-Exp-45 | [2-Exp-45_day_hour_encoder_architecture.md](2-Exp-45_day_hour_encoder_architecture.md) | 日/時間帯 Encoder の GRU vs MLP 比較（パラメータ整合の対照つき・5 seed） |
| 2-Exp-46 | [2-Exp-46_epoch_budget_component_stability.md](2-Exp-46_epoch_budget_component_stability.md) | 成分解釈の学習量依存性（epochs 120 / patience 16 と 60 の対照） |
| 2-Exp-47 | [2-Exp-47_component_combination_views.md](2-Exp-47_component_combination_views.md) | 日成分（量）× 交互作用成分（形）の組み合わせ可視化 |
| 2-Exp-48 | [2-Exp-48_main_table_long_budget.md](2-Exp-48_main_table_long_budget.md) | 主表 4 variant を epochs 240 / patience 24 で取り直し、収束と効果量を再確認 |
| 2-Exp-49 | [2-Exp-49_masked_day_training.md](2-Exp-49_masked_day_training.md) | 日のランダムマスク学習が短履歴推定・移植性・隠した日の day 成分に与える効果 |
| 2-Exp-50 | [2-Exp-50_latent_swap_counterfactual.md](2-Exp-50_latent_swap_counterfactual.md) | 潜在表現の差し替えによる軸間の漏れ量（中心化出力分解 / 中心化なし / 潜在分割） |
| 2-Exp-51 | [2-Exp-51_prospective_screening.md](2-Exp-51_prospective_screening.md) | 適用対象の事前スクリーニング（過去窓→将来窓、未来日マスク条件） |
| 2-Exp-52 | [2-Exp-52_unified_future_horizon.md](2-Exp-52_unified_future_horizon.md) | 統一アーキテクチャの未来日性能を 7 日マスク・240 epoch で再現確認 |
| 2-Exp-53 | [2-Exp-53_baseline_diagnosis.md](2-Exp-53_baseline_diagnosis.md) | 基準値診断: どの基準値の後にどの残差構造が残るかを残差振幅の帰無分布比で判定（permutation の p 値は実データで判別せず） |
| 2-Exp-54 | [2-Exp-54_centering_effect_long_budget.md](2-Exp-54_centering_effect_long_budget.md) | 中心化の効果量と頭打ち位置を epochs 480 / patience 48 で確定（centered と no_center の 2 variant） |
| 2-Exp-55 | [2-Exp-55_axis_usability_and_centering.md](2-Exp-55_axis_usability_and_centering.md) | 軸構造の利用可能性（oracle 上限と汎化）と、中心化が成分の大きさを情報にすること。打ち消し比は 60〜960 epoch で不変（精度優位は 480 で符号反転）、epoch 軸に獲得は観測されず |
| 2-Exp-56 | [2-Exp-56_centering_convergence_point.md](2-Exp-56_centering_convergence_point.md) | 中心化の収束点での優劣（epochs 960 / patience 96）と打ち消し比の学習曲線（事前登録） |
| 2-Exp-57 | [2-Exp-57_interaction_cofiring_campaigns.md](2-Exp-57_interaction_cofiring_campaigns.md) | 交互作用成分の同時発火（同一商品・多店舗・同日）とキャンペーン列の対応。未使用系列・期間で再現し、上位は全店 1 日半額施策。記録列での説明は 1.5 割 |
| 2-Exp-58 | [2-Exp-58_calendar_weekday_feature.md](2-Exp-58_calendar_weekday_feature.md) | 曜日特徴を窓内日番号から暦の曜日に修正したときの主結果・未来日結果への影響 |
| 2-Exp-59 | [2-Exp-59_time_encoding_ablation.md](2-Exp-59_time_encoding_ablation.md) | 時刻表現（なし / 整数 / sin・cos）× 日エンコーダ（MLP / GRU）の分離。表現は全条件で効かず、構造は窓内で MLP、未来日で GRU が良い |
| 2-Exp-60 | [2-Exp-60_history_head.md](2-Exp-60_history_head.md) | 未来日の弱点の切り分け。損失を未来日だけにしても改善せず、系列・時間帯成分への履歴経路で MAE 0.05719 → 0.05394（探索的、成功条件の事前登録なし） |
| 2-Exp-61 | [2-Exp-61_joint_profile.md](2-Exp-61_joint_profile.md) | 24 時間の残差プロファイルを潜在表現（`z_global` / `z_hour`）に入れる。MAE 0.05719 → 0.05440、事前登録の「強い支持」。出力側経路 0.05394 に迫る |

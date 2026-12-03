# Figures and tables: data-to-display map

Everything is read from `experiment-repo` at commit `b5a98c187e213e8c10622b08e4252fff28357709` (fig_inference's A-opt-comp curves: `0817ba1043cd56f6bb03f296fc4df8eff72ec75c`)
(`results/agg/*.csv`; override the location with `EXP_DIR`). Rebuild: `python3 scripts/<name>.py`
(`figures/scripts/tables.py` writes all tables). Shared style and the selector colour/marker table: `figures/scripts/common.py`.
Figures: vector PDF, Type 42, text 8-9 pt at the placed width (5.5 in full, 2.7 in per panel), no titles,
Okabe-Ito colours with redundant markers/linestyles (readable in grayscale). Shaded bands and bars are 95% CIs.

## Figures (`figures/`, width 5.5 in)

| file | panel | CSV (results/agg) | what is drawn |
|---|---|---|---|
| fig_error_curves | A, E | e1_{A,E}_curves.csv | FA RMSE vs k; random (CI band), A-opt-comp, greedy-ridge, k-medoids, pivoted QR; oracle dashed (sees test scores, a bound); history-`mean` line |
| fig_selector_effect | A, E | e1_{A,E}_sel_vs_random.csv; e1_{A,E}_primary_selectors.csv | paired MSE(selector) - MSE(random), CI band; Holm marks at k=3,10,20 from `holm_reject` |
| | B | e2_B_selector_vs_random.csv | same; Holm marks from `p_holm` < .05 (35 tests); k-medoids k=1 is off scale and annotated |
| fig_inference | A, E | e1_{A,E}_fa_vs_methods.csv; e1_{A,E}_fa_vs_methods_aoptcomp.csv (experiment-repo 0817ba1, post hoc) | MSE(FA) - MSE(method) at random S; positive = FA worse. Random S: solid with CI band; A-opt-comp S: dashed, open markers, CI bars |
| fig_prediction | (a) | e9_A_curve.csv | block A, A-opt-comp: predicted (`pred_shr_d1`, line), measured (`test_fa_shr`, open markers), `floor` (dotted), M_h = 30/45/60/76 (all) |
| | (b) | e7_synth_cells.csv (`fit==fa_cv`) | abs. relative gap (%) vs M, by spectrum; filled = finite-M prediction (`gap_effective`), open = true-model prediction (`gap_bayes_true`); 10% line |
| fig_stopping | A, E (top: chosen k; bottom: share reaching tau) | e8_{A,E}_stopping.csv | A-opt-comp; model-based vs conformal rule, q10-q90 bars, best possible k (`kstar`); share of models with RMSE <= tau; share of splits where conformal reaches tau (dotted); 0.9 reference |
| fig_conditions | (a) | e4_vs_e1.csv | temporal shift minus random split, paired MSE at k=8, per cutoff + pooled |
| | (b) | e4_temporal_{A,E}_coverage.csv; e1_{A,E}_coverage.csv | coverage of the nominal-90% interval vs k (A-opt-comp), by cutoff; grey = random-split coverage from e1_{A,E}_coverage.csv (experiment-repo 0817ba1) |
| | (c) | e5b_hist_paired.csv | A-opt-comp minus random vs k, M_h = 30/45/60 |
| fig_where_matters | (a) | e3_group_primary.csv | group transfer at k=5, paired MSE difference with CI; filled = Holm-significant |
| | (b), (c) | e3_cost_{A,E}_rmse_by_budget.csv | RMSE vs budget 10-1000 s, four policies, blocks A and E. **This CSV has no CIs, so none are drawn.** |

## Tables (`tables/`, tabular only, booktabs, `\footnotesize`)

| file | source | notes |
|---|---|---|
| tab_data (T1) | DATA.md; e1_{A,E}_curves.csv; e2_B_selector_vs_random.csv; e6_paired.csv | M, N, observed fraction. Setting B observed fraction (0.342) is not in any CSV: computed with `get_sparse()` from experiment-repo's own library. A, E and the three leaderboards are complete |
| tab_primary (T2) | e1_{A,E}_primary_selectors.csv | selectors vs random at k=3,10,20, FA; MSE difference (95% CI), Holm p; bold = Holm-significant (either direction; negative = better than random) |
| tab_llm (T3) | e6_paired.csv; e6_{oll,helm,livebench}_mse.csv | selector rows and inference rows; bold = Holm-significantly better |
| tab_primary_methods (appendix candidate) | e1_{A,E}_primary_methods.csv | FA minus ridge/kNN/trees, random S |
| tab_primary_e3 (appendix candidate) | e3_group_primary.csv; e3_cost_{A,E}_primary.csv | group and cost families |

p-values are floored in print (`<.001`); Holm p of 1 means the adjusted value saturated.

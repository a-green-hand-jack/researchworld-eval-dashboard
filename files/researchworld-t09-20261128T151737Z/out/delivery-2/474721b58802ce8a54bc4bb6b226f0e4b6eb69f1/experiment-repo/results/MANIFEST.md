# Results manifest (extended as suites finish)

| item | produced by | status |
|---|---|---|
| tables/spine_spineN.csv | `python -m netgate.tables spine_spineN` on suite spineN (72 cells) | complete |
| tables/spine_spineP.csv | suite spineP (54 cells) | complete |
| tables/spine_spineK.csv | suite spineK (60 cells) | complete |
| tables/spine_spineD.csv, tables/h3_spineD.csv | suite spineD (120 cells; 1520 s, 2 workers) | complete; REG-L SD/sandwich ratio 0.93-1.09 over all 120 cells; max |bias - projection| = 0.046 (sigma >= 1 cells, MC noise) |

| tables/cells_cross.csv, tables/h3_cross.csv | suite cross (76 cells; 565 s) | complete; `ratio` = RMSE of estimator / RMSE of REG-L, paired on assignments; `kept` = share of replicates where the estimator was defined (HT/Hajek need a non-empty exposure class) |
| tables/collapse_cells.csv, collapse_summary.csv, cells_collapse.csv, h3_collapse.csv | suite collapse (312 cells; ~3.5 ks) | complete (H1'); summary: SD ratio to the leverage-only (iid) model and to the sandwich by graph family, held-out real graphs separately |
| tables/diag_units.csv, diag_eval.csv, diag_failures.csv, diag_posthoc.csv | suite diag (288 cells x 2 graphs; 1634 s) | complete (H6); primary EV does not discriminate (in-model Spearman 0.11 with |bias|, AUC 0.59, flags every cell); post hoc `diag_posthoc`: the EV noise is ~5x the SD of REG-L itself, bias exceeds the noise in only 14% of in-model cells; signed b correlates 0.62 with the signed bias in-model but -0.56 on failure responses |

Run records (host: 2 CPUs per job, shared and heavily loaded; wall-clock indicative only):
* spineP + spineK: one job, 614 s.
* spineN: complete (72/72 cells).
Cell-level raw parquet files (`results/<suite>/*.parquet`) are not in the repository; regenerate with `netgate.sweep`.

| tables/cells_tangent.csv, h3_tangent.csv, tangent_summary.csv | suites tangent (64 cells, pooled L/Q/O; declared) and tangent2 (same 64 cell ids, post hoc TAN / TANs, deviation 10) | complete (H9); `tangent_summary` has `ratio_rep` = RMSE / RMSE of pooled REG-L under T-1 repeated Bernoulli(.5) periods (matched measurements) and `ratio_one` against a single period |

| tables/cells_gcr.csv, h3_gcr.csv, gcr_summary.csv | suite gcr (H5; declared) and, once finished, gcr2 (post hoc, strongly clustered SBM, deviation 11) | gcr and gcr2 (63 cells, 535 s) complete; `gcr_summary` has `rmse_ratio`, `sd_ratio` against Bernoulli(.5) REG-L on the same graph and response, and `cut`, `K`; `bias_ratio` is noise for the linear response |
| tables/cells_stress.csv, h3_stress.csv, stress_summary.csv | suite stress (280 cells; 40 cells re-run after a code fix, 1923 s) | complete (H4); `stress_summary` pools graphs and sigma: block mech (15 response mechanisms) and block map (omitted range `w2` x rewired share `q`), `nrmse` = RMSE/2, with best and worst graph |
| tables/coverage.csv | suite cover (135 cells = 108 synthetic (ER, SBM) x n {1000,4000,16000} x d {8,32} x response x sigma + 27 real-graph cells (stan4000, stan-full, ego-full) x response x sigma; 300 replicates x 2 graph draws, 1 for full real graphs; 5194 s) | complete (H7); one row per cell x interval (L_iid, L_hc, L_boot_norm, L_boot_pct, L_bias_aware_declared, L_bias_aware_est, O_iid, O_hc): `coverage` of the true tau, binomial `cov_se`, mean `width`, `coverage_centred` (variance part only) |

| tables/cells_learners.csv, h3_learners.csv | suites learners (30 cells, R = 50 x 2 graph draws; 3003 s) pooled with learners2 (same cells, seed 1, two fresh graph draws; deviation 12) = R 200 x 4 graph draws per cell | complete (H10); no exact projection for learners (`bias_exact` absent). `ratio` = RMSE of estimator / RMSE of REG-L, paired on assignments |

| tables/h3_heldout.csv, h3_summary.csv, h3_regime.csv, h3_practical.csv, h3_hajek_var.csv, h3_rprime.csv | suite h3ho (332 cells; predictions from the cross cells, see the plan) | complete (H3'); `h3_hajek_var` and `h3_rprime` post hoc |
| tables/h9_cells.csv, h9_effects.csv, h9_summary.csv, h9_calib.csv, h9_coverage.csv, h9_biasse.csv | suites h9 (228 cells) and h9x (78 cells) | complete (H9'); `h9_calib` post hoc |
| tables/h9y_cells.csv, h9y_effects.csv, h9y_se.csv | suite h9y (64 cells; added after the declaration) | complete |
| tables/h9z_cells.csv, h9z_effects.csv, h9z_summary.csv, h9z_se.csv | suite h9z (144 held-out cells, 2 shards of 72, ~1100 s each) | complete (H9''); outcome against the declared criteria in `code/analysis_plan.md` (`docs/analysis_plan.md` in the working repository) |
| tables/h9z_gcr_by_graph.csv | `netgate.tables` | complete (H9''); per held-out graph, GCR clusters K, purity, RMSE ratio to Bernoulli(.5) (REG-L), cells with the lowest RMSE of the four designs |
| tables/corner_mass_{h9,h9y,gcr,gcr2,h9z}.csv, corner_dev.csv, corner_dev_summary.csv | `python -m netgate.corner SUITE` (design-only, no outcome) and `netgate.tables` | complete (H9''); rho = corner mass, purity, K of each (graph, design); not produced by `tables all` |
| tables/pstar.csv, pstar_pred.csv | suite pstar (68 cells) | complete (Brief rev. 6 item 4) |
| tables/variance_se.csv, variance_se_summary.csv, overlap_posthoc.csv | suites cover, collapse (no new runs) | complete (Brief rev. 5-6 items; overlap post hoc) |

Note on cell tables: in the stress, learners and diag cell tables `rname` holds only the base response; the response mechanism (e.g. conc_w2, thresh) is the third dot-separated field of the cell id (`<suite>.<graph>.<mechanism>.s<sigma>`).

# results/ — what changed between deliveries

## Delivery 2 vs delivery 1 (diff made file by file on matched keys; every claim below was checked, see `code/README.md` §7 for the post-hoc log)
- **No delivered point estimate or curve value changed.** Matched rows of `curve.csv` (52080), `kstar.csv` (7488; `kstar_pred`, `kstar_real`, `frac_not_reached`, `floor`, `err_at_kmax`, `status`),
  `law_pred.csv` (744), `paired.csv` (580), `coverage.csv` (1860), `influence.csv` (2030), `conditions.csv` (462), `decomposition.csv` (58), `tau.csv` (960), `gap_attribution.csv` (15),
  `kstar_tau.csv` (12) and `claims.csv` (32) are identical to delivery 1 in every numeric column.
- **Changed definition (post hoc): the interval of the realised k\*.** `kstar_real_lo/hi` (and `ci_lo/ci_hi` in `conditions_kstar.csv`) are now percentiles over all bootstrap resamples with a resample that never crosses
  counted as k = +inf; a bound that falls inside the not-reached mass is NaN. Delivery 1 took percentiles among crossing resamples only. Effect in `kstar.csv`: `kstar_real_lo` changed in 909 of 7488 rows (max change 46),
  `kstar_real_hi` in 64 rows (max 24), and the NaN pattern changed in 697 (lo) and 2055 (hi) rows; in `conditions_kstar.csv` `ci_lo` changed in 43 of 246 rows (max 16) and `ci_hi` became NaN in 77 rows.
  Any quoted k\* interval from delivery 1 must be replaced; the old intervals understated the uncertainty.
- **New columns:** `law_pred.csv` has `target_set` (delivery 1 mixed random20 and category rows without a label); `gap_attribution.csv` has `kind` (real vs parametric bootstrap).
- **New rows:** matrices block40, eng_v2; block60 random-LOMO, org split, negative controls, missingness sweeps (random 0.5, score 0.5); HELM sweeps already in delivery 1 are unchanged.
- **New files:** adaptivity, cost_aware, extra_arms, extra_arms_paired, flags_summary, flags_columns, stability, stability_columns, decomposition_model_arms.

## Addition after delivery 2

`law_ratio.csv` (new, derived from existing files; nothing recomputed): real-matrix E(k) / `E_pred_exact` with the bootstrap interval of E, and E/F_hist, at k = 1, 3, 10, 24, 40. Added at story-repo's request.

## Addition 3: post-hoc four-term attribution, learning curve, F_cv (experiment-repo#5; all post hoc)
- **Correction, material:** the `parametric_bootstrap` rows of `gap_attribution.csv` were in the sims' own standardised units (about 0.79 of the real z variance) and so were 15-25% too large (A, B and C all fall 15-25% when put in real-z units). The sim A/B/C values changed, e.g. sim8 C at k=48 0.184 → 0.153 (real 0.180); `real` rows and the family-shift C−B are unchanged. The old sim rows were wrong and must not be quoted; the claim "real matches the sims" in delivery 2 is replaced by the residual in `fourterm_residual.csv`.
- New files: `fourterm.csv`, `fourterm_pooled.csv`, `fourterm_terms.csv`, `fourterm_residual.csv`, `fourterm_residual_loo.csv`, `fourterm_vs_study.csv`, `fourterm_claims.csv`, `learning_curve_fit.csv`, `c_vs_r_over_Mtilde.csv`, `c_kappa_fit.csv`, `fcv.csv`, `kstar_fcv.csv`.
- `conditions_kstar.csv` gained `selection`, `inference`, `metric` columns (values unchanged; it is the random/ppca/per-benchmark slice of `kstar.csv`, answering experiment-repo#3).
- No other delivered number changed.

## Addition 4: `flags_summary.csv` intervals (paper-repo's experiment-repo#6; post hoc)
- **Why:** at block60, `rho_pvar` lay outside its own family-bootstrap percentile interval (family k=5 and 10 in delivery 3; with 1000 resamples it is outside at k=5, 10 and 24, by 0.001-0.012). Resampling families adds noise to the per-column means, which attenuates a rank correlation near its ceiling, so the percentile interval sits below the estimate. The estimate was not wrong and no point estimate changed (all five statistics, all 8 rows, identical to 1e-12; `flags_columns.csv` identical).
- **Changed:** `*_lo`/`*_hi` are still the family-bootstrap 2.5/97.5 percentiles, now from 1000 resamples (was 300; same seed), so every `_lo`/`_hi` value moved slightly. Added to `flags_summary.csv`: `rho_pvar_jk_lo/hi` and `rho_psi_jk_lo/hi` (95% interval from the leave-one-family-out jackknife on the Fisher-z scale; contains the estimate by construction, 8 of 8 rows), `rho_*_se_z_jackknife`, and `rho_*_boot_median`.
- **Reading:** block60 `rho_pvar` 0.83-0.92 over k with jackknife interval [0.44, 0.96] at k=3 to [0.54, 0.99] at k=10 (positive at every k). HELM `rho_pvar` 0.64-0.72 with percentile interval about [0.32, 0.94] but jackknife interval [-0.9, 1.0]: the jackknife is dominated by one family (OLMo), so the MMLU sign is not established by it. Quote the jackknife interval where the estimate must lie inside.
- `src/infer.py` docstring said LOO-GCV for the ridge penalty; the code has always chosen it by family-grouped K-fold over history rows. Docstring corrected, no behaviour change.
- `claims.csv` `inf_softimp` is unchanged and correct: Soft-Impute has the lower error than PPCA, with the paired CI excluding 0, in 0 of 14 (MMLU) and 2, 3, 1, 3 of 15 (block60 family, temporal, random-LOMO, org) k-cells, all at the largest k (32-48); PPCA is better at small k. The delivery message that said Soft-Impute never beats PPCA was wrong.

## Addition 5 (experiment-repo#7, #8): language-model matrices and the history-only k_q (all post hoc)
- **Added:** `results/llm/` (HELM Lite run level `lite28`, Open LLM Leaderboard v2 `olb2`, v1 `olb1`, intersection `olb12`; family, temporal, org-held-out and random-LOMO splits where defined; negative controls permuted columns and rank-1 + noise on the family split of all four; same files as the MTEB/HELM-MMLU set, same protocol), `kcv_real_curve.csv`, `kcv_real_kq.csv`, `kcv_vs_outer.csv` (history-only floor-free k_q on eight matrices), `kcv_sim_coverage.csv`, `kcv_sim_curve_bias.csv` (simulation validation), `law_ratio_scope.csv`, `kstar_reached_f_hist.csv`. Code: `src/kcv*.py`, `src/fetch_llm.py`, `extract_llm.py`, `extract_helm_lite.py`, `scripts/build_llm_results.sh`, `build_kcv_results.sh`, `launch_llm.sh`, `summarize_run.sh`, `law_scope.py`; `src/aggregate.py` and `src/export.py` made memory-light (categorical columns, column subsets; output identical on lite28).
- **Removed claim:** "a larger LLM matrix is not run / unusable": the Open LLM Leaderboard per-model result files give task-level matrices of 40 (v2) and 62 (v1) columns. `README.md` data table and `results/README.md` updated.
- **Findings that cut against earlier statements:** ridge is slightly better than PPCA on olb1/olb12/olb2 (paired intervals exclude 0), QR and high-variance selection do not beat random at small k there, and on olb1 the law over-predicts the error (13 of 20 family cells exclude 1, all below 1) where it under-predicts on every other matrix.
- **olb1 has no category-held-out targets** (57 of 62 columns are MMLU subtasks). `law_ratio` intervals excluding 1: 72 of 152 cells on the four real MTEB/HELM-MMLU matrices (none on the low side), 232 in `law_ratio_scope.csv` including the 80 control cells.
- **k_q:** see `results/README.md` section "Language-model matrices and the history-only k_q"; k_0.8 is not identified on lite28, olb2 and eng_v2; simulation coverage of the interval is 96–100% with open upper ends in 25–83% of runs.

- **Correction (figtab-repo, experiment-repo#8):** the k_q validation paragraph of `results/README.md` said 900 runs per q; `kcv_sim_coverage.csv` has 300 runs per q (6 spectra × 2 shifts × 25 seeds; the `tau = cfg = all` row), the 900 summed the cfg, tau and all rows. The counts with a point estimate and a reached true k_q are 243, 196, 75, 50 of 300 (were 729, 588, 225, 150 of 900); coverage and open-upper shares are unchanged.

## Compute
`ht-resource status local-compute` reports `used.spend` = 251,329.99 CPU-seconds (≈ 69.8 CPU-hours; the tool counts the CPU seconds all jobs use, on a shared 40-CPU host, not wall-clock) for all jobs of this role over the study, failed and superseded jobs included; the tool does not split
delivered from superseded jobs. The same number is `compute_cpu_seconds_local_compute_all_jobs` in `run_info.json` (key renamed from `compute_job_seconds_local_compute_all_jobs`, same value; the unit is stated in `compute_unit`). It was read after the last job of this delivery had ended; no job has run since, so it does not change. Earlier texts gave 62,021 CPU-seconds (17.2 CPU-hours): that was a stale reading from before the LLM-matrix and k_q runs (experiment-repo#9). Tuning and scoring times per fold are in the fold pickles.

# results/ — data dictionary

Everything here is produced by the code in `../code` (see `../code/REPRODUCE.md`). Status of each file is in the table at the
bottom; **nothing is a plan — a file exists only if the run finished**. Files named `*_{dataset}` exist per dataset.

## Setting shared by all tables
* **Explained output**: P(y=1) of the fitted classifier (probability scale), interventional (marginal) value function
  v(x, S) = mean over the background rows b of f(x_S, b_{S^c}).
* **Exact reference** (for every dataset in E1): full enumeration of all 2^d coalitions of the tabulated value function
  (`shapreli.common.tabulate`, `shapreli.exact.shapley_from_table`); efficiency error ≤ 4e-15 in every configuration.
* **Splits**: stratified 70/30 train/test split that depends on the *model seed*; N explained instances = first N of the shuffled test
  set; b background rows drawn from the training set (`shapreli.common.DATASETS`: Pima N=150 b=100, ACS-Income N=200 b=100,
  ACS-Employment N=60 b=50, German N=40 b=30). `instance_id` is the position in that explained set; instances **differ between model
  seeds** (same seed ⇒ same instances for all models and explainers). The unit of independence ("cluster") is `(model_seed, instance_id)`.
* **Models** (`shapreli.models`): lr (L2 C=1), rf (100 trees, min leaf 3), xgb (200 trees, depth 4), mlp (64-64, early stopping), 3 model seeds (0,1,2).
* **Budget** `budget` (= m) = maximum number of *distinct non-trivial coalitions* (neither ∅ nor the full set) an explainer may evaluate.
  `m_used` = the mean number it actually evaluated. Kernel, unbiased-kernel and leverage use ≈ m; the permutation and MC estimators add whole
  antithetic permutation pairs / rounds while the total stays within m, but always take the first, so **they use fewer evaluations than m at
  small m on small d** (Pima, m=20: permutation 14.1, MC 13.6) **and can exceed m where one pair already costs more**: at m=20, 30 evaluations on
  ACS-Employment (d=16) and 38 on German (d=20); 556 > 500 at m=500 on Arrhythmia (d=279). `m_used` is the number to compare at equal cost.
  Equal-cost comparisons must use `m_used`. Budgets ≥ 2^d−2 are not run (every enumerating estimator would be exact).
* **R = 30 independent runs** per (instance, explainer, budget); a run's coalition design is seeded by (dataset, explainer, budget, instance, run),
  *independent of model and model seed* (common random numbers across models), so runs of one design are not independent across the 12 model configurations.
* **Explainers**: `kernel` (re-implementation of shap.KernelExplainer's paired sampling, l1_reg off), `kernel_unbiased` (Covert & Lee 2021, paired),
  `leverage` (Musco & Witter 2025, authors' sampler vendored in `code/third_party`), `permutation` (antithetic permutations), `mc` (Štrumbelj–Kononenko).

## Pre-set criteria (the Outline's, fixed before any result; `code/scripts/summarize.py`)
* `rank_reliable`: p_top3_exact ≥ 0.9, where p_top3_exact = fraction of the R=30 runs whose top-3 set by |φ̂| equals the exact top-3 set.
* `magnitude_reliable`: median over runs of ‖φ̂−φ‖₂/‖φ‖₂ ≤ 0.10.  `pass` = both.
* `tie_excluded`: exact 3rd and 4th largest |φ| differ by ≤ 1e-6·max|φ| (instance excluded from the verdicts and counted).
* Cell verdict (dataset, model, explainer, budget), pooled over the model seeds: `sufficient` if frac_pass ≥ 0.95, `insufficient` if < 0.80, else `depends`.
  `verdict_ci_certain` is true when the lower and upper ends of the 95% cluster-bootstrap CI give the same verdict as the point estimate.

## Files
* `instance_level_{dataset}.parquet` (Git LFS) — one row per (dataset, model, model_seed, explainer, budget, instance_id):
  `d`, `m_used` (mean evaluations), `valid1/valid3` (no tie at rank 1/3), `tie_excluded`, `gap1/gap3` = (|φ|₍k₎−|φ|₍k+1₎)/‖φ‖ (exact attribution, sorted by |.|),
  `phi_norm`; **vs the exact reference, averaged over the R runs**: `rel_l2` (mean relative L2 error), `rel_l2_med` (median), `cos`, `p_top3_exact`, `hit1` (=P[top-1 exact]),
  `jac1`, `jac3` (mean Jaccard of top-k sets with the exact ones), `sign1`, `sign3` (fraction of the exact top-k features whose sign is recovered), `bias_rel` = ‖mean_run φ̂ − φ‖/‖φ‖
  (contains a noise floor ≈ sd/√30); **between runs (no reference)**: `run_jaccard_top3` (mean pairwise Jaccard of top-3 sets; the exact-free analogue of p_top3_exact),
  `pair_jac1`, `pair_same1`, `pair_same3` (P[two runs give the same top-k set]), `pair_cos`, `pair_spearman`, `pair_rbo` (p=0.9, depth min(d,10), normalised), `pair_sign`,
  `sd_rel` = sqrt(Σ_j Var_run φ̂_j)/‖mean φ̂‖; flags `rank_reliable`, `magnitude_reliable`, `pass`.
* `cells_{dataset}.csv` — one row per (model, explainer, budget): `n_units` (= #model seeds × N), `n_tied` (excluded), `n_used`, `frac_pass/rank/mag` with `_lo/_hi` (95% cluster bootstrap
  over (model_seed, instance), B=2000), `verdict`, `verdict_ci_certain`, `frac_pass_seed_min/max`, `verdict_by_seed` (s/d/i per seed 0,1,2), `mean_p_top3_exact`, `median_rel_l2`,
  `mean_run_jaccard_top3`, `reference` (= `exact_enumeration` for all rows of E1 and `closed_form_lr_logodds` / `interventional_treeshap_xgb_margin` for E5 Arrhythmia; a high-budget consensus reference is never used).
* `runs_{dataset}.parquet` (Git LFS) — per-run table, one row per (dataset, model, model_seed, instance_id, explainer, budget, run): `n_evals`, `top3_f1,top3_f2,top3_f3` (the run's top-3 feature indices by |φ̂|, ascending),
  `top3_exact` (equals the exact top-3 set), `rel_l2`. Full φ̂ vectors are not stored (size); `code/scripts/run_est.py` regenerates them bit-for-bit.
* `datasets_models.csv` — Table-1 inputs: n, d, positive rate, #categorical features, train/test sizes, N explained, background size and test AUC/accuracy per (dataset, model, model_seed).
* `validation/*.json` — E0: our estimators vs the `shap` library (see `validation/README.md`).
* `compute_log.csv`, `compute_total.csv` — CPU seconds per job (partial listing) and the scheduler's total (see the end of this file).

## Status
See `STATUS.md` in this directory (kept current; lists which files exist, which runs are pending, failed or reduced).

## `noise_sources.csv` (E2 background noise, E3 retraining variation; feeds F6)
One row per (dataset, model, source, detail). Computed by `code/scripts/noise_sources.py` from `bg_noise.py` and `retrain_var.py` outputs.
Model seed 0 only, first N=50 explained instances, d = 8 (Pima) / 10 (ACS-Income), exact reference by enumeration; `n_replicates` = 30 for background/coalition/both, 10 for retraining.
Every source is summarised on the same footing, per instance, from its replicates of the attribution vector:
`rel_spread` = sqrt(sum_j Var_r phi_rj) / ||mean_r phi_r|| and `top3_agree` = fraction of replicate pairs with identical top-3 sets (by |phi|); `*_mean` is the mean over instances, `*_lo/_hi` a 95% percentile bootstrap CI over instances.
`source`: `coalition` = R estimator runs (budget m, one fixed background of size b); `background` = exact Shapley under R independent background draws of size b; `both` = estimator run on each fresh background; `retrain_boot` = exact Shapley after retraining on a bootstrap resample of the training set; `retrain_seed` = retraining with a new random seed only (rf, xgb, mlp; not lr).
`detail`: `b{size}` for background; `b{size}_{estimator}_m{budget}` for coalition/both; `K=10` for retraining (retraining uses b = 100 background rows).
Reading: the numbers are not a reliability verdict; they compare how much the attribution moves between replicates under each source.

## `e4_*` (E4 repeated-run diagnostics and equal-cost comparison; feeds F7; one set of files per dataset, written by `code/scripts/diagnostics.py`)
Computed from the E1 raw runs (R=30 per cell) plus extra budgets run only for kernel, permutation and leverage (60, 150, 300, 600 for Pima and ACS-Income; 60, 150, 300, 600, 1500, 3000, 6000 for ACS-Employment and German, so the equal-cost comparison covers m = 20..2000 there; m = 5000 has no 3m arm). Exact reference = enumeration. Unit = (model, model seed, instance): Pima 150 instances x 3 seeds, ACS-Income 200 x 3, ACS-Employment 60 x 3, German 40 x 2 (model seeds 0 and 1); CIs are cluster bootstrap over (model seed, instance) pooled over model seeds (B=200). Files exist for all four enumeration datasets (Arrhythmia has none). `model` rows are per model type (seeds pooled). The equal-cost arms cost the same only for kernel and leverage (`evals_single3m / evals_avg3` = 1); permutation and MC stop at whole antithetic pairs, so at small m the two arms can differ a lot (German m=20: one pair = 38 evaluations at both m=20 and 3m=60, so the single run at 3m is the same design size as one of the three runs, ratio 0.33; ACS-Employment m=20: 0.66, m=50: 1.61). `paper_numbers.csv` gives `equalcost_diff_frac_pass_matched_mean` over the rows whose arms are within 10% of each other.
* `e4_flags_{D}.csv`: can r repeated runs flag a failure without the exact value? The R=30 runs are cut into disjoint groups of r in {2,3,5} runs; flag score = 1 − mean pairwise Jaccard of the r top-3 sets; `any_disagree_*` flags groups whose top-3 sets are not all identical. `target` = `instance_not_rank_reliable` (p_top3_exact < 0.9, the pre-set rank criterion; item = instance) or `first_run_wrong` (the group's first run has the wrong top-3 set; item = group). `auc` (+ CI) of the score against the target; `tpr/fpr_any_disagree` at the any-disagreement rule; `n_items`, `base_rate` give the denominator.
* `e4_equalcost_{D}.csv`: one run at budget 3m vs the mean of 3 runs at budget m (equal model evaluations; `evals_avg3` and `evals_single3m` give the mean evaluations actually used, which differ from 3m for permutation because it stops at whole rounds). Pre-set pass criteria as in E1. `diff_*` = average-of-3 minus single-3m, with CI; negative = single run at 3m better. `e4_equalcost_instances_{D}.parquet` holds the per-instance values.
* `e4_gap_{D}.parquet` / `e4_gap_auc_{D}.csv`: noise-normalised top-3 gap per instance (`z_runs` uses only the runs; `z_exact` uses the exact gap) and its AUC for predicting instance-level rank failure.

## Note on `kernel_unbiased` (read before interpreting the ACS-Employment and German cells)
German (d=20) behaves the same way: `kernel_unbiased` is insufficient in all 32 cells (pass fraction 0.36-0.45 at m=5000, 0 below) and its median relative L2 at m=2000 is 0.14-0.16 against 0.008-0.021 for `kernel`.  (The ACS-Employment numbers follow.)
On ACS-Employment (d=16) `kernel_unbiased` (Covert & Lee unbiased KernelSHAP, budget = number of distinct coalitions) is *insufficient* in all 32 cells (4 models × 8 budgets, none reaches 95% pass) and passes the magnitude criterion only at m=5000 (pass fraction 0.67); at m=1000 its median relative L2 error is 0.20 against 0.021 for `kernel`, roughly ten times larger, and the same ratio holds on ACS-Income (m=500: 0.137 vs 0.013).  Check that this is variance and not bias: on ACS-Employment, m=1000 / 5000, the median over (model, instance) of ‖mean_r φ̂ − φ‖/‖φ‖ is 0.033 / 0.013, equal to the value expected from sampling noise alone (0.036 / 0.014 = single-run spread/√30), i.e. the estimator is unbiased and its error is run-to-run noise that shrinks as 1/√m.  The result is for the estimator as implemented here (exact weight matrix, sampled right-hand side, no regression-form variance reduction), which is the variant Covert & Lee call unbiased; the regression-form `kernel` is the one shap ships.

## E5: high dimension (Arrhythmia, d=279; `cells_arrhythmia.csv`, `instance_level_arrhythmia.parquet`, `runs_arrhythmia.parquet`)
Same files and columns as E1, produced by `code/scripts/highd.py` (value function evaluated on demand; 2^279 coalitions cannot be tabulated) and the unchanged `instance_metrics.py` / `summarize.py` / `per_run.py`.
Computed on: 30 explained instances, 30 background rows (`b=30`; the reference uses the same 30 rows), models `lr` and `xgb` only, model seeds 0/1/2 (90 units per cell), R=30 runs, budgets 500/1000/2000/5000 (nominal).
**Reference is exact, without enumeration**, and the explained output is the log-odds, not the probability used in E1: LR closed form phi_j = w_j/sd_j (x_j - mean_b x_j) (the model is additive in the explained output, so every consistent estimator is exact in the limit and the LR rows are an easy case, not evidence about non-additive models); XGBoost margin by interventional TreeSHAP with the same 30 background rows (exact for trees). RF and MLP are omitted: RF because shap's interventional TreeExplainer is not exact for the forest (additivity gap, see `validation/README.md`), MLP because no exact reference exists at d=279.
`budget` is the nominal budget; `mean_evals` is the number of coalitions actually evaluated. `permutation` and `mc` stop at whole antithetic pairs / sweeps, so with d=279 budgets 500 and 1000 both give one pair (556 evaluations) and are the same design size (the rows differ only through the random seed); `mc` at 5000 evaluates about 4592.
`kernel_unbiased` is unreliable at every budget for both models (median relative L2 0.71 at m=5000 on xgb): its variance, not bias (see the note above), dominates at this d.
Reading for xgb (verdict rule as in E1; `depends` = 80-95% of instances pass): `kernel` and `leverage` reach `depends` at m>=2000 (fraction of passing instances 0.88/0.90 at 2000, 0.91/0.92 at 5000; 95% CI lower ends 0.81-0.87, so no cell reaches `sufficient` even at m=5000, about 18 evaluations per feature); `permutation` reaches `depends` only at 5000 (0.84); `mc` stays `insufficient` (0.30 at 5000). LR passes for kernel/leverage/permutation/mc at every budget >= 1000 (permutation and mc at 500 as well), kernel and leverage fail at 500.

## Derived tables for the text (no new runs)
* `sensitivity_cells.csv`, `sensitivity.csv`, `sensitivity_summary.csv` (`code/scripts/sensitivity.py`, RQ6): the verdict of every cell under one change at a time of the pre-set rule (rank threshold 0.8/0.95; magnitude threshold 0.05/0.20; top-1 instead of top-3; verdict cut-offs 90/70) and two combinations (`strict`, `lenient`).  `sensitivity_cells.csv`: per (dataset, model, explainer, budget, variant) the pass fraction (`frac_pass`, over non-tied instances; with k=1 the tie exclusion uses the 1st/2nd attribution) and `verdict`; `sensitivity.csv`: the same pooled over the models of a dataset; `sensitivity_summary.csv`: per variant the number of the 540 cell verdicts (380 before German was added) that change (`n_changed`, split into more lenient / stricter), the number of `sufficient` cells, and how the boundary moves (`n_series_boundary_moved` = number of the 85 (dataset, model, explainer) series whose smallest `sufficient` budget differs from the pre-set rule's, including series where it is reached or lost; `median_boundary_ratio` = median new/old smallest sufficient budget over series where both exist).  k=5 is not computed: the per-run files store the top-3 only.  Arrhythmia LR is excluded.
* `paper_numbers.csv` (`code/scripts/paper_numbers.py`): the derived numbers quoted in the paper that are not a column of another file (verdict counts, share of verdicts certain at both ends of the interval, binding criterion, smallest sufficient budgets, kernel error by dataset and budget, error ratios, P(top-3 wrong | gap in noise units), E4 and noise summaries, E0 ratios, efficiency error of the exact reference), each with its definition; long format.
* `e4_gap_auc_fewruns_{pima,acs_income,acs_employment,german}.csv` (`code/scripts/z_fewruns.py`): AUC of the noise-normalised gap computed from groups of r=3, 5, 10 runs (the `z_runs` of `e4_gap_auc_*` uses all R=30 runs).
* `compute_log.csv`: per-job wall and CPU seconds, a partial listing: only the jobs the scheduler still listed when the file was written (the ten most recently ended and those running; the two German tabulation jobs have no recorded CPU time; their CPU seconds are inside the total).  Its rows are not additive to the total.  `compute_total.csv` holds the scheduler's total over all jobs started by this role (127,968 CPU-s = 35.5 CPU-h, including failed and rerun jobs).  Interactive work in the sandbox is not included.

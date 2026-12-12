# Result files: what each file and column is computed on

Written from the functions that compute them (`src/analyze.py`, `src/analyze_grid.py`, `src/metrics.py`, `src/strat.py`, `src/runtime.py`, `src/models.py`, `src/cost.py`).
All files are tidy CSV. **Always filter on `table` before aggregating**; rows of different `table` values answer different questions and are never pooled.

## Definitions used in every file
* **instance** = one test row of one trained model (one model per dataset × model, seed 0). A **run** = one call of an explainer with its own seed (background fixed unless `redrawn`).
* **Primary score (`p_agree`, per instance `p_<ε>`)**: for two runs a, b of one instance, j* = argmax_j |φᵃ_j|; they *agree* iff the regret (max|φᵇ| − |φᵇ_{j*}|)/max|φᵇ| ≤ ε **and** sign(φᵃ_{j*}) = sign(φᵇ_{j*}). The per-instance score is the mean over ordered pairs of distinct runs (R runs → R(R−1) pairs); the cell score is the mean over instances. `ε = 0.10` unless a column/`eps` says otherwise.
* **CI** (`ci_lo`, `ci_hi`): percentile cluster bootstrap over instances, 2000 resamples, seed 0, 95 %. It covers which instances were drawn; it does **not** cover training randomness, the choice of the background, or the dataset. `wilson_lo/hi`: Wilson interval treating the cell score as a proportion of N instances (conservative; the bootstrap is degenerate when every instance scores 1).
* **verdict** at ε = 0.10: `sufficient` if CI-low ≥ 0.95, `insufficient` if CI-high < 0.80, else `undecided`; `verdict_wilson` the same with the Wilson interval. In `sweep.csv` the thresholds are the `threshold` column (low = 0.80).
* **chance levels** (`chance_uniform`, `chance_perm`): exact expected agreement if j* were uniform with a random sign (`uniform`), or if a's entries were permuted within the vector (`perm`); computed from the same runs, no Monte Carlo.
* **margin** = (|φ|₍₁₎ − |φ|₍₂₎)/|φ|₍₁₎ of an attribution vector. `margin_mean` = margin of the mean of the instance's R run vectors (plug-in margin; computed from the runs, not from the reference), `margin_single` = mean over runs of each run's own margin, `margin_screen` = margin of the mean of 4 independent screening runs (stratified set only; independent of the scored runs).
* **budget**: `m` = argument passed to the explainer (KernelSHAP `nsamples`, permutation sampling = number of coalition evaluations rounded down to whole permutations of 2d+1), `m_eff` = coalition evaluations actually used (shap enumerates complete subset sizes first), `m_random` (scaling.csv) = `m_eff × frac_random_budget`. Each coalition evaluation costs B = 50 model rows.
* **regime**: `enumerated` (all 2^d coalitions evaluated, KernelSHAP only: no explainer noise), `partial` (some complete subset sizes enumerated, the rest sampled), `sampled` (nothing enumerated; does not occur at any default), `random` (permutation sampling: random at every budget).
* **explainers**: `kernel` = shap 0.51.0 KernelExplainer with `l1_reg=False`; `kernel_dflt` = the default call (`l1_reg="num_features(10)"`, which zeroes all but 10 features when d > 10: a different estimator, never merged with `kernel`); `perm` = antithetic permutation sampling; `kernel_rb`, `perm_rb` = the same two with the background re-drawn at every run (`table = redrawn`).

## cells.csv — one row per cell (dataset, model, explainer, m, output_space, table)
`dataset, model, model_class (blackbox = MLP/SVM, calibration = LR/RF/GBM), explainer, m, m_eff, is_default, instance_set, background (fixed|redrawn), d, B, output_space (prob = predicted probability; logit = LR log-odds), regime, n_enumerated (coalitions enumerated), frac_random_budget (share of m_eff that is random), N (instances), R (runs per instance), p_agree, ci_lo, ci_hi, chance_uniform, chance_perm, p_agree_l2 (secondary: regret scaled by ‖φ‖₂ instead of max|φ|), wilson_lo, wilson_hi, verdict_wilson, verdict, n_to_decide (undecided cells only: instances at which a Wilson interval centred on the observed mean would decide; empty if not within 10⁵), top1 (same argmax |φ| in two runs; `flip_rate_plain` = 1 − top1), topk_jaccard (top-3 sets), sign_all (fraction of features with equal sign), cosine, rel_l2 (‖a−b‖/‖(a+b)/2‖), margin_half_corr (correlation over instances of the margin of the mean of the first and second half of the runs), p_vs_ref, p_vs_ref_lo, p_vs_ref_hi, ref_kind (exact | treeshap | lr_logit), n_ref, p_agree_refsub, table`.
`table` values:
| table | what the rows are | instances | runs |
|---|---|---|---|
| `headline` | default budget of each explainer, all datasets × models (MLP, SVM, and calibration LR/RF/GBM) | random sample, first N = 100 of a fixed random permutation of the test set (the one undecided cell is extended sequentially to N = 200 and says so in `N`) | R = 10 |
| `grid` | budget grid points (5 budgets incl. the default) of black-box cells | first 40 instances | R = 20 (R = 10 at the top budget except Pima/ACSIncome) |
| `logit_calibration` | LR in log-odds space, closed-form reference | as headline | R = 10 |
| `stratified` | margin-stratified instances, ≤ 12 per screening-margin stratum, never in headline counts | disjoint from the random sample (own index range) | R = 10 |
| `redrawn` | background redrawn at every run (`kernel_rb`, `perm_rb`) | first 50 of the random sample | R = 10 |
`p_vs_ref` (where a reference exists): mean over runs of ½(agree(run→ref) + agree(ref→run)) against exact enumeration (d ≤ 16: 40 instances; d = 18–21: 10 instances), interventional TreeSHAP (RF/GBM; 100 instances) or the closed form (LR, log-odds). `n_ref` is the number of instances that have a reference (the first ones of the sample; ≤ `N`); `p_vs_ref` and its bootstrap CI are over those instances only, and `p_agree_refsub` is the run-vs-run `p_agree` on the same instances, so the two are comparable.

## sweep.csv — headline cells only, over ε × threshold
Key columns as in cells.csv (`dataset, model, model_class, explainer, m, is_default, instance_set, table, regime, d, output_space`) × `eps` ∈ {0.02, 0.05, 0.1, 0.2, 0.3} × `threshold` ∈ {0.90, 0.95, 0.99}; `p_agree, ci_lo, ci_hi, chance_uniform, chance_perm, verdict` (insufficient below 0.80).

## instances.csv — one row per (table, dataset, model, explainer, m, instance)
`p_<ε>` (primary per-instance score at each ε of the grid), `l2_<ε>`, `chu_<ε>`, `chp_<ε>` (uniform/permutation chance at ε), `pref_<ε>` (vs reference, where one exists), `top1, topk_jaccard, sign_all, cosine, rel_l2`, `margin_mean, margin_single, margin_half1, margin_half2`, `norm_mean` (‖mean φ‖₂), `var_runs` (unbiased across-run variance of φ summed over features), `pred_prob` (model output f(x) of the instance), and for `stratified` rows `margin_screen`, `stratum_lo`.

## scaling.csv — variance of the estimate vs budget (grid table, black-box cells)
`row_type = point`: `m, m_eff, m_random, regime, frac_random_budget, N (instances common to all budgets), R, var_runs_mean` (mean over instances of `var_runs`), `var_runs_rel_mean` (same, divided by ‖mean φ‖²).
`row_type = fit`: OLS slope of log(mean_i var) on log(x), `x_axis ∈ {m_random, m_total}`, `exponent, exponent_lo, exponent_hi` (95 % bootstrap over instances, same resample at every budget), `exponent_rel*` (same for the relative variance), `consistent_with_minus1` (−1 inside the CI), `n_points, m_min, m_max`, `fit_set` (`all_points` = pre-stated rule; `m_ge_2d` = points with m_eff ≥ 2d), `fit_domain` (`power_law_domain`; `low_d_finite_population` = Pima/ACSIncome KernelSHAP, where m approaches the number of coalitions: show as points, not as a fitted exponent). The fits are over a 16× range of budget.

## equal_compute.csv — one run at budget m vs the mean of k runs at m/k
Per (dataset, model, explainer, k ∈ {2, 4}, m): `m_single, m_part, m_eff_*` (partial budget matched within 5 % of m_eff/k), `N` (instances), `R_single`, `groups_G` (number of disjoint k-run groups averaged), `frac_random_single/part, n_enum_part, regime_single/part, p_single, p_avg, diff = p_single − p_avg, diff_lo, diff_hi` (paired instance bootstrap of the difference), `winner` (`single`, `averaged`, `none_detected` by the CI of `diff`). The score of the averaged estimate is the same pair-agreement among the G group means.

## budget_needed.csv — per (dataset, model, explainer) on the grid
`m_eff_needed` = smallest grid `m_eff` whose point score ≥ 0.95 and for which every larger grid point is also ≥ 0.95 (point estimates, N = 40: `reached_within_grid = 0` means "not reached within the grid"), `needed_regime`, `max_m_eff, p_at_max, p_at_default, default_m_eff, n_points, N, threshold, eps`.

## margin_curve.csv, margin_crossing.csv
`margin_curve.csv`: `scope` (`pooled` = headline random-sample instances of non-enumerated black-box cells, per explainer; `stratified_by_screen_margin`, `stratified_by_screen_margin_per_dataset`, `stratified_by_plugin_margin` = stratified set), `margin_type` (`reference_or_mean` = the instance's `margin_mean`, the plug-in margin of the mean of its R scored runs; no exact reference is used despite the label, which is kept so that files others read do not change; `single_run` = `margin_single`; `margin_screen` = margin of the 4 independent screening runs). The plug-in margin is computed from the same R runs that are scored (a pair is 2 of the R), so it is a noisy estimate of the true margin that is not independent of the agreement; the `stratified_by_screen_margin` scope is the one whose margin is independent of the scored runs, `bin_lo, bin_hi, margin_mean (bin mean), n, p_agree, ci_lo, ci_hi`. Never mix `scope`s in one curve.
`margin_crossing.csv`: smallest margin at which an isotonic increasing fit of `p_<0.1>` on margin reaches 0.95 (`margin_at_095`, bootstrap `lo/hi` over instances, `frac_boot_not_reached` = share of resamples that never reach 0.95).

## dtrend.csv, dtrend_rule.csv
Nested wide-ACS task (acs_income d = 10, acs_wide20/40/60) at default budget, headline rows; `dtrend_rule.csv`: pre-stated rule (`rule_met` = CI-high at d = 60 below CI-low at d = 20; applies to `kernel`/`perm`, `in_pre_stated_rule`). Differences across datasets other than through d carry no CI.

## redraw_vs_fixed.csv
Paired difference on the same instances (first 50 of the random sample): `p_redrawn, p_fixed, diff, diff_lo, diff_hi` (paired instance bootstrap), `winner` (`fixed_higher`, `redrawn_higher`, `none_detected`), `N, R = 10, eps`.

## strat_selection.csv
Selected stratified instances: `dataset, model, instance, screen_margin, stratum_lo, rank_in_stratum, n_pool, n_in_stratum_pool`. Selection uses 4 plain-KernelSHAP screening runs (run indices 100–103) per pool instance, the lowest instance indices within each margin stratum; scored runs 0–9 are independent of the screening runs.

## models.csv, cost.csv, runtime.csv
`models.csv`: `dataset, model, n_train_used, cv_auc, hp, test_auc, test_acc, n_test, base_rate_test, fast_path_max_abs_diff` (max |fast predictor − scikit-learn `predict_proba`|).
`cost.csv` (and `cost/`): measured speed of each model/explainer/dataset at the default and multiples of the budget (`sec_per_run, model_rows_per_run, rows_per_sec`), single thread, on a shared host; this was the planning cost model.
`runtime.csv`: one row per run-file chunk, `wall_s` = measured single-thread wall seconds of that task, `model_rows`, `n_instances`, `n_runs`; the sum is the CPU time of the study (reported in README). Wall seconds on a shared host are indicative, not benchmarks.

# Results data dictionary (experiment-repo → `results/` of paper-repo)

Every file here is produced by a script of `code/` (command per file in `code/REPRODUCE.md`). Nothing is an estimate of anything but the
quantity named; each statistic is computed once (`analysis/summarize.py` for verdict-level files, the script named in each section for the
others) and the export scripts only rename, annotate and check. The complete per-case set (every run × budget × claim) is the
files `results/per_case/DATASET_MODEL.npz` (copies of `scores/*.npz` from the work directory, one file per cell, Git LFS in the delivered repository; arrays `[claim]__[estimator]` of shape instances × repeats × budgets).

## What every row is computed on
- **Game.** Interventional Shapley value function with a fixed deployed background of K = 50 training rows; the explained output is P(y=1)
  (probability) for all four model classes. The full table v(S) of all 2^d coalitions is computed for each instance, so the reference φ\* is
  **exact** (`reference_type = exact`) and there is no reference noise (and no reference-half ceiling). An estimator run is simulated by table lookup.
- **Cells.** Datasets: `pima` (d=8), `acs` (d=10, ACS-PUMS income, folktables), `german` (d=20), and the German subsets `german10`, `german14`,
  `german17` (first d attributes of a fixed random permutation; d-axis, 100 population instances only, no margin-stratified set, no library runs).
  Models: `lr`, `rf`, `gb`, `mlp` (seed 0; hyper-parameters in `src/shapstab/models.py`). A cell = dataset × model.
- **Instances.** `population` = 100 test rows drawn uniformly (verdicts use these); `margin_strat` = 100 further rows, 25 per quartile of |p−0.5|
  (stratified on the model score; **not** a population; descriptive). `n_instances = 100` per set.
- **Estimators** (`estimator`, short code in files that use the code):
  `kernel_paired` (`ks`: paired sampling, kernel-weighted least squares with the empirical A, efficiency constraint; the standard estimator);
  `kernel_paired_cl` (`ks_cl`: Covert–Lee exact-A unbiased estimator on the *same* coalitions as `ks`);
  `permutation_antithetic` (`perm`); `kernel_default` (`lib`: `shap.KernelExplainer` 0.51.0 with `l1_reg=False` on the mask game;
  enumerates every coalition when the budget ≥ 2^d−2, hence exact for d ≤ 11 at the library default budget; for d=20 its repeats are fewer, see `n_repeats`).
- **Budget grid.** m_j = 2·round((2d+2048)·2^j/2), j = −6…4 (11 budgets; j=0 is the library default 2d+2048). `budget` = nominal model evaluations
  per instance (same x axis for every estimator); `budget_realised` = evaluations actually used (2 + 2·pairs for kernel; 2 + 2(d−1)·pairs for permutation).
  A budget with fewer than one pair gives NaN (no verdict).
- **Repeats.** R = 100 independent runs per instance for `ks`, `ks_cl`, `perm`. Within a repeat the budgets are prefixes of one stream
  (a run at each budget is distributed as an independent run; budgets of one repeat are correlated, so **every interval resamples instances**,
  2000 resamples, fixed seed). Library runs: Pima/ACS R=20 at all budgets; German R=100 at j=−1,0,1 and R=20 elsewhere (population instances only).
  `two_run` claims use the repeat pairs (2k, 2k+1): 50 pairs per instance.
- **Seeds.** SeedSequence([crc32(cell name), instance, repeat]) (library: [crc32(cell), instance, repeat, budget index, 77]).
- **Reliability** r_i of a binary claim = (Σ successes + 1)/(R+2) (Beta posterior mean) over the repeats of instance i; continuous claims: mean.
- **Verdict** (τ = 0.9 primary; 0.8 and 0.95 reported): (i) lower 2.5% of the instance bootstrap of the mean r_i ≥ τ and (ii) the share of instances
  with r_i ≥ τ is ≥ 0.90 (point estimate decides) → `adequate`; (i) only → `adequate_on_average_not_on_subset`; else `not_adequate`.
  The *operating point* is the smallest grid budget with (ii) (an upper bound within a factor 2; at the grid floor = "≤ the smallest budget").

## Claims (`claim`)
`top1` (largest |φ| feature, ties by index); `topk3` (= `top3set`: set of the 3 largest |φ|), `topk5` (d ≥ 15); `rbo` (RBO_ext, p=0.9 at **depth 3**,
ordered top-3 lists); `rank3exact` (exact order of the top 3); `sign` (sign of φ for features with |φ\*| ≥ 0.05·max|φ\*|); `signall` (all signs);
`rel_l2_le_0.10` (event relL2 ≤ 0.10, the vector claim); `agree2_*` (two runs agree with each other). Descriptive means, no verdict: `topk3_kappa`
(Nogueira chance-corrected overlap), `topk3_overlap`, `rel_l2_mean` (mean relL2; can exceed 1). Chance levels of every claim: `validity.json` (`chance_d*`).
Ranks use |φ| with stable argsort (ties by index); instances whose top two |φ\*| tie within 1e-12 are flagged `unseparated`, near-tied (< 1e-3 max|φ\*|) `near_tied`.

## setting_level.csv  (one row per dataset, model, estimator, claim, estimand, budget, instance_set, tau)
| column | meaning |
|---|---|
| dataset, model, d | cell and number of features |
| estimator, claim, estimand | as above; `estimand` = `vs_reference` (one run against exact φ\*) or `two_run` (two runs against each other) |
| budget, budget_realised, budget_x_default, is_default | nominal / realised evaluations; budget ÷ (2d+2048); `is_default` marks j=0 |
| n_pairs | antithetic pairs (kernel/permutation); library: sampled/enumerated coalitions. 0 ⇒ NaN reliability |
| instance_set, n_instances, n_repeats | see above (`n_repeats` is per row: library rows 100 or 20) |
| tau | threshold (0.8/0.9/0.95); NaN for descriptive claims |
| reliability_mean, reliability_lo, reliability_hi | mean over instances of r_i and its 95% percentile instance-bootstrap interval |
| share_ge_tau, share_lo, share_hi, share_ge_0.8 | share of instances with r_i ≥ tau (and ≥ 0.8) and its interval |
| cond_i, cond_ii, verdict, borderline | the two conditions, the label, and `borderline` = share interval straddles 0.90 (not classified in the paper) |
| reference_type, seed_note | `exact`; seed rule |

## operating_points_tidy.csv  (one row per dataset, model, estimator, claim, estimand, instance_set, tau)
`op_ii_budget`: smallest grid budget with share ≥ 0.90 (condition ii; the rule fixed in advance, **the operating point**); `op_stable_budget`: smallest budget from which
the verdict is `adequate` at every larger one; `op_ii_budget_conservative`: smallest budget with the **lower** end of the share interval ≥ 0.90 (reported next to the point rule;
NaN = not reached); NaN in `op_*` = not reached within the grid. `op_ii_x_default` = budget ÷ (2d+2048). The grid is discrete (factor 2). Use `verdicts.csv`/`operating_points.csv`
for the raw verdict-level files (same numbers, internal column names `est`, `set`, `b_idx`, `m_nominal`, `n_units` = realised evaluations, `label`, `op_ii_m`, `op_stable_m`).

## model_level.csv
n_train, n_test, positive rate, test AUC and accuracy of each fitted model (seed 0), per dataset (German subsets: the subset-d model).

## instance_level.parquet  (experiment-repo#2 item 2; one row per dataset, model, estimator_code, instance, budget; 200 instances × 11 budgets × 3 estimators per cell)
`estimator_code` ∈ {ks, ks_cl, perm}; `instance_set`; `budget`, `n_pairs`;
`r_top1`, `r_topk3`, `r_sign`, `r_rbo`: measured reliability r_i (all 100 repeats, posterior mean for binary claims; claims as defined above);
`r_top1_h1`, `r_topk3_h1`: the same on repeats 50–99 only (the covariance of `ks` is estimated on repeats 0–49, so H1 for `ks` is checked on the other half; H1 files use `r_top1_h1` for `ks`, `r_top1` for the others);
`g_mv_top1`, `g_mv_topk3`: oracle Gaussian plug-in with the full covariance Σ(m) of the estimator at that budget (Monte Carlo, 4000 draws): P(argmax |X| = exact top-1) and P(top-3 set = exact top-3 set), X ~ N(φ\*, Σ(m));
`g_pw_top1`: pairwise plug-in Φ(gap_abs/sigma_gap); `sigma_gap`: SD of |φ̂_1|−|φ̂_2| of the two exact-top features from Σ(m); `gap_abs`: exact gap; `z_oracle` = gap_abs/sigma_gap;
`var_ratio_emp_over_oracle`: mean over features of the empirical variance over 100 repeats ÷ diag Σ(m) (≈1 when the covariance matches the runs);
Σ(m): `ks_cl` = M C_u Mᵀ/n, `perm` = C_u/n from a 20,000-pair oracle stream, `ks` = Oracle-Approximating-Shrinkage covariance of repeats 0–49;
`score` = model P(y=1) at the instance, `margin` = |score − 0.5|, `interaction_share` = Σ(φ\*−main effect)²/Σφ\*² with main effect v({i})−v(∅), `unseparated`, `phi_max_abs`, `near_tied` (see Claims).
NaN where the budget has no pair (`n_pairs` = 0).

## h1_plugin.csv, h1_bins.csv  (H1: Gaussian plug-in for top-1, population instances; `h1h2_summary.py`)
`h1_plugin`: per dataset, model, `estimator_code`, budget: `mae_mv` / `mae_pw` = mean over the 100 instances of |r_i − g_mv_top1| / |r_i − g_pw_top1| (r_i = `r_top1_h1` for ks, `r_top1` otherwise);
`noise_floor_mv` = expected MAE if g_mv were exactly right (binomial simulation with the same R: 200 draws; ks R=50, others R=100); `mae_mv_minus_floor`; `mean_signed_resid_mv` = mean(r−g);
`holds_mv`/`holds_pw` = MAE ≤ 0.05 (the pre-registered H1 criterion). Rows with 0 pairs are dropped.
`h1_bins`: the same (r, g_mv_top1) points of all budgets of a cell pooled and cut in 10 **equal-width bins of g_mv_top1** (`gbin`), `n` points per bin, `g_mean`, `r_mean` = bin means of g_mv_top1 and of
measured top-1 reliability r_i. Because r ≈ 1 almost everywhere the bins have little resolution near 1: draw the curve from `instance_level.parquet` (g_mv_top1, g_pw_top1 against r_top1 and budget).

## h2_*.csv  (H2: does non-additivity predict the operating point?)
`h2_model_nonadd.csv`: model-level non-additivity 1−R² of a backfitted additive fit to P(y=1) on 2000 test rows (20 quantile bins per numeric feature).
`h2_instance.csv`: per cell, estimator, budget, Spearman correlation across instances of `interaction_share` with measured `r_top1`, and the partial Spearman given `z_oracle`.
`h2_cells.csv`: per estimator × claim, Spearman correlation across cells of non-additivity with log2(operating point) (τ = 0.9, population, `vs_reference`, cells whose operating point is reached),
cell-bootstrap 95% interval (2000), `supported` = lower end > 0 and ρ ≥ 0.5; `spearman_classmean_vs_log2op` uses the model-class mean of non-additivity.

## e4a_cells.csv, e4a_association.csv  (E4a: synthetic interaction family, d=12, 6 interaction strengths ρ × 3 seeds = 18 cells; 200 instances per cell of which the first 100 (population) are scored)
`e4a_cells`: per synthetic model (`model` = `r{ρ·100}s{seed}`), `estimator_code`, claim, tau: interaction strength `rho` (share of the logit variance from pair/triple terms), `seed`,
`nonadd_1mR2` (as in h2), `mean_interaction_share`, operating points. `e4a_association`: Spearman across the 18 cells of `nonadd_1mR2` with log2(operating point), bootstrap interval over cells, `supported` (same rule as H2).
The supporting verdict-level files are in `synth/`.
**KS-CL on the synthetic family.** The `ks_cl` operating points (top-1 ≈ 4–8k evaluations at every ρ, including the nearly additive ρ=0) do not follow non-additivity because the exact-A estimator
has a variance floor that does not vanish on an additive game: on the exactly additive control (Pima logistic regression, log-odds game) `ks` and `perm` have relL2 = 0 at every budget, while `ks_cl` has relL2
0.85 at 32 evaluations, 0.15 at 1k and 0.04 at 33k (`validity.json`: `additive_control_*`). Its operating point is therefore set by estimator variance, not by interactions, and the association is reported as
not supported for `ks_cl` (the C4 statement is per estimator). Unbiasedness and coverage of its in-run SE are fine (`validity.json`).

## lib_check.csv  (E0(d'): `ks` against the library KernelExplainer at j = −1, 0, +1, population instances)
Per dataset, model, claim ∈ {top1, topk3, sign}, budget: `mean_ks`, `mean_lib` (mean r_i), `diff`, `share_*`, labels at τ = 0.9, `n_repeats_lib`, `lib_exact_enumeration` (budget ≥ 2^d−2: library is exact),
`pass_diff_le_0.05`, `pass_same_label`, `pass` = both. The criterion was fixed in DESIGN §7.3 for German; Pima/ACS are reported with the same rule.

## e1b_paired.csv, e1b_oppoint.csv  (E1b: estimators at equal evaluations, population instances)
`e1b_paired`: per dataset, model, claim, estimator pair (a, b), budget: instance-mean reliability of each, `diff` = mean_a − mean_b with a paired instance-bootstrap interval (same resamples), `n_evals_*` realised evaluations (permutation uses whole pairs),
`n_repeats_*` non-missing repeats. `e1b_oppoint`: `log2_ratio` = log2(op_a/op_b) of the operating points (τ=0.9) recomputed on every resample, interval, and whether either was censored (not reached → counted as 2× the top budget; `censored_*`, `boot_censored_share_*` the share of resamples in which it was censored).

## e3_prediction.csv, e3_rate.csv  (E3: predict the operating point from the pilot noise)
Pilot budget m0 = smallest grid budget with ≥ d pairs; `sigma_source` = `oracle` (SD over the 100 repeats at m0), `inrun` (median over repeats of the in-run SE; `ks_cl`, `perm` only),
`inrun_split` (median over repeats of |difference of the two half-run estimates|/2/0.6745; all estimators; a single run's information only). σ is scaled to budget m by (pairs(m0)/pairs(m))^½; predicted reliability Φ(gap/σ) (top1, topk3) or mean_i Φ(|φ\*_i|/σ_i) (sign);
`op_predicted` = smallest grid budget ≥ m0 whose predicted share(≥ τ) ≥ 0.90; `op_measured` = the same rule on the measured r_i; `log2_error` = log2(op_predicted/op_measured) (NaN if either is not reached);
`op_measured_at_or_below_m0` = the cell is already adequate at the pilot budget (prediction not testable); `mae_instance_reliability` = mean |predicted − measured| r_i at the operating point. `e3_rate`: median log-log slope (per doubling) of σ against pairs (theory −0.5).

## e7_context_ratio.csv  (E7: explainer noise against model-refit noise, first 50 population instances)
Per dataset, model, estimator, budget (j=0 and j=−3): `sigma2_exp_mean` = mean over repeats, features, instances of (φ̂−φ\*)²; `sigma2_refit_mean` = mean over features of the variance (ddof 1) of the exact φ\* across 5 bootstrap-refit models (same learner on a bootstrap resample of the training rows; same background and instances);
`ratio` = the first ÷ the second with an instance-bootstrap 95% interval; `share_reversed` = share of instances with σ²_exp > σ²_refit; `refit_test_auc_*`. 5 refits are few: the interval reflects instances, not refit-seed variance.
Library-default KernelSHAP is exact for d ≤ 11 and has σ²_exp = 0.

## cert_auc_ece.csv, cert_reliability_bins.csv, cert_escalation.csv  (H5: the in-run certificate for top-1)
Unit of a **run** = (population instance, repeat, budget with ≥ 2 pairs) of a cell and estimator; target y = this run's top-1 equals the exact top-1 (single-run correctness, not τ-reliability).
Scorers (probabilities of y, all from in-run information only): `always_trust` (base rate), `budget_only` (log m), `margin_only` (log m, model margin), `gaussian_z` (Φ of in-run gap/σ), `certificate_raw_z`
(logistic regression on [z_gap, top-1 split agreement, top-3 split agreement, log m]; **as planned**, DESIGN §5), `certificate_log1p_z` (same with log(1+z_gap); **post hoc**, chosen after the Pima/ACS held-out results were seen, so German is its only untouched test), `*_margin` (plus model margin).
σ of the gap: in-run SE (`ks_cl`, `perm`) or split-half (`ks`). The earlier file `cert_auc_ece_v0_raw_zgap.csv` is superseded by the `certificate_raw_z` rows and is removed.
`cert_auc_ece.csv`: `scheme` = `LODO` (fit on the other datasets, all models; **primary**), `LOMO` (fit on the other three model classes), `within_dataset_2fold` (split by instance parity); `heldout` = held-out dataset or model class;
`range`: `pooled_all` (all budgets), `within_budget` (one budget, `b_idx`; reduced scorer set and 200 bootstrap resamples), `pooled_restricted_base_0.1_0.9` (pooled over the budgets whose held-out base rate of y lies in [0.1, 0.9]; `n_budgets` says how many);
`auc`, `ece` (15 equal-count bins) with 95% instance-clustered bootstrap intervals (500 resamples; the fitted scorers held fixed, so intervals are conditional on the fit), `dauc_*`: paired difference of AUC of each certificate variant minus the scorer;
`base_rate` (share of y = 1), `n_runs`, `n_instances`, `n_budgets`. **Always read AUC and ECE beside `base_rate`:** pooled over budgets the base rate is ≈ 0.97–0.99, so ECE is near 0 for every scorer and cannot separate them; AUC can; the restricted and within-budget ranges are where calibration is informative.
`cert_reliability_bins.csv`: reliability-diagram bins (10 equal-width bins of predicted probability: `n_runs`, `mean_pred`, `mean_obs`, Wilson 95% `obs_lo/hi`) per estimator, scheme, heldout, range (`pooled_all` or restricted), scorer.
`cert_escalation.csv`: utility at equal total evaluations. Rule: a run whose certificate probability is < θ is replaced by a fresh independent run at 4× the budget (`fresh`, **primary**: extra cost 4m) or by the continued stream at 4m (`continue`: extra 3m). With f the share escalated,
total evaluations per run are m(1+4f) (resp. m(1+3f)). The comparator `uniform` = mean top-1 reliability of all runs at that total budget, by linear interpolation in log2(budget) between the two bracketing grid budgets (primary), with sensitivity columns
`rel_uniform_low_bracket` / `rel_uniform_high_bracket` and differences `diff_vs_low/high` (interval over (dataset, model, instance) clusters, 500 resamples). Escalation is evaluated for scorers `certificate_raw_z`, `certificate_log1p_z`, `gaussian_z`, `budget_only`, `margin_only`.
**Exact matched-total comparator (added after the main grid; `scripts/fine_grid.py`).** The stored repeat streams were re-evaluated (same seeds, float32 storage as in the main grid; the 11 main-grid budgets reproduce the stored scores exactly, asserted in `escalate.py`) on a grid of steps of 2^(1/4) from 2^-6 to 2^4.5 times the library default, for the 100 population instances of the 12 main cells and the three sampling estimators; the per-case top-1 outcomes are in `fine_grid_top1.npz` (bit-packed; see `analysis/export_fine.py`). The columns `rel_uniform_fine`, `diff_fine` (+ `_lo`, `_hi`), and `diff_fine_vs_low/high` (+ intervals; the two neighbouring fine points) give the difference escalate − uniform at the matched total m(1+4f), the uniform reliability read from that curve by linear interpolation in log2 between neighbouring fine points (a 4× finer bracket than the main grid; a residual interpolation error remains and is bounded by the two neighbouring points). **These are the primary comparator; the main-grid columns (`diff`, `diff_vs_low/high`) are kept as the original coarse version.** Per cell: *win* (the intervals of `diff_fine` and of both neighbouring-point differences above 0), *loss* (all below 0), *undetermined* (point-estimate signs of `diff_fine_vs_low` and `diff_fine_vs_high` differ; `fine.n_undetermined` in `numbers.md`). Effect sizes are small: the largest positive difference for default `ks` is 0.004 in absolute reliability (`fine.max_diff`), and the losses at the smallest budget are large (−0.02 to −0.07). The cell counts treat the 54 (budget, θ) cells of a (scheme, estimator, scorer) as separate tests with no multiplicity adjustment and they are strongly dependent (same instances, nested θ); read them as a pattern, not as 54 independent tests.
Cells with share escalated f = 0 or f = 1 are excluded from these counts (no escalation, or every run replaced).

**Population and feasibility (correction, 2026-12-06).** For `perm` the smallest budgets give no estimate on German (d = 20: one permutation costs 2(d−1) evaluations), stored as NaN in the main grid; `fine_grid.py` stores such a run as 0. A first version of the fine comparator averaged these zeros in, so for `perm` at the first budgets `rel_uniform_fine` was too low (0.63 where the base reliability is 0.96) and `diff_fine` up to 0.34. Now (i) fine points whose budget gives no pair/permutation (`pairs_for_budget` = 0) are masked, and (ii) every comparator curve of a cell (main-grid interpolation, bracket points, fine curve) is computed on the clusters that have a run at the cell's budget, i.e. the population of the escalated runs; `escalate.py` asserts that the fine curve reproduces the main-grid mean on that population. Only `perm` cells at budget indices 0–1 changed (the `ks`, `ks_cl` values are identical); the `perm` `fine.max_diff` is now ≤ 0.012 for every scorer and fold, and the win/loss counts of the primary scorers are unchanged (e.g. LODO `perm` certificate_raw_z 33 win / 0 loss, undetermined 2 → 0). The large negative differences for `ks`/`ks_cl` at budget index 0 (−0.08/−0.13) are not this artefact: those cells are feasible for every cluster (the exact comparator reproduces the main-grid mean there) and the budget-only/margin-only scorers escalate many runs at a 3–4× total budget at which uniform sampling is already at 0.84–0.98.

## validity*.json, e0d.csv  (E0)
`validity.json`: exact tables against closed-form additive/interaction games (max abs difference ≈ 1e-16), unbiasedness and in-run SE coverage of the estimators on synthetic games, additive-control relL2, chance levels per claim, library-model-vs-table checks.
`validity_lookup.json`: lookup implementation of LR/MLP against sklearn `predict_proba`. `validity_trees.json`: value tables against interventional TreeSHAP (RF probability, GB log-odds) per dataset: max abs difference and relative to the scale of φ.
(Pima RF has a 1.4e-4 absolute difference — 5.5e-4 relative — of unknown origin; ACS and German agree to ≈1e-8 relative.) `e0d.csv`: E0(d): runs as prefixes of one stream against freshly seeded single-budget runs: `identity_max_abs_diff` (code identity) and
the per-claim reliability difference with its z.

## timing_{pima,acs,german}.csv
Seconds per run of the model-evaluation part (m coalitions × K=50 background rows through the fitted model, one core; component `model_evals`) and of each estimator's own overhead (`ks`, `ks_cl`, `perm`, from a value table) per budget; median of 3 on a contended host (`host_load1m_at_start`): treat as upper bounds.
Seconds per run = `model_evals` + the estimator's overhead.

## daxis.csv  (E5: German at d = 10, 14, 17, 20)
One row per (model, estimator, claim, d), τ = 0.9, population instances, vs the exact value: `op_ii_budget`, `op_ii_x_default` (÷ 2d+2048 of that d), `default_budget`, `share_instances_ge_tau_at_default` and `mean_reliability_at_default` (grid index j=0), `op_nondecreasing_in_d` (per series: is the operating point, in evaluations, non-decreasing over the four d; NaN if one is not reached).
The four datasets are **different retrained models on nested feature subsets** (first d of one random permutation of the attributes), not one model at four dimensions: d is confounded with the model and the subset. Descriptive; 100 population instances per cell, 4 models, no library runs, no margin-stratified set.

## bigrun_control.csv  (E6 control: one run at 4× the budget vs the mean of 4 runs)
Population instances, claims top1 and top3set, estimators ks, ks_cl, perm. For budget index b (4× is b+2): the 100 repeats are cut into 25 disjoint groups of 4; a group's estimate is the mean of its 4 estimates at budget b (total evaluations ≈ 4 × budget b);
`mean_avg4_small` = mean over instances of the share of groups whose averaged estimate gets the claim right; `mean_single_big` = mean over instances of the share of the 100 single runs at budget b+2 that get it right (raw shares, no prior);
`diff` = small − big with a 95% instance-bootstrap interval. Budgets within a repeat are prefixes of one stream, but the 4 repeats of a group are independent, so this is a fair equal-cost comparison. Library runs excluded.

## controls.csv  (sensitivity of the association claims; `analysis/controls.py`)
One row per (`analysis`, `estimator`, `claim`, `setting`): the Spearman correlation between model non-additivity (H2, 12 real cells) or interaction strength 1−R² (E4a, 18 synthetic cells) and the log2 operating point, recomputed under τ = 0.8 / 0.95, the conservative operating point (share lower bound ≥ 0.90), and leave-one-out of each dataset, model class (H2), interaction strength or seed (E4a); `n_cells` = cells with the operating point reached; `ge_0.5` = Spearman ≥ 0.5.
Point estimates only, no interval: a stability check of the point estimate. The H2/E4a decision rule (interval excludes 0 and ρ ≥ 0.5) is applied to the primary setting only (`h2_cells.csv`, `e4a_association.csv`).

## Assumption parameters (fixed in DESIGN before the runs; values here, not only definitions)
| parameter | value | where |
|---|---|---|
| background rows K (deployed) | 50, same for every instance of a cell | `scripts/prep.py` |
| budget grid | m_j = 2·round((2d+2048)·2^j/2), j = −6…4 | `scripts/run_cell.py` |
| repeats R | 100 (library: 100 at j=−1,0,1 on German, 20 elsewhere) | `scripts/run_cell.py`, `scripts/run_lib.py` |
| τ | 0.9 primary; 0.8, 0.95 sensitivity | `analysis/summarize.py` |
| verdict share threshold | 0.90 (point estimate decides); `op_ii_budget_conservative` uses the lower interval end | `analysis/summarize.py`, `analysis/export_tidy.py` |
| near-tie / unseparated | gap < 1e-3 max|φ*| / < 1e-12 | `analysis/export_instance.py`, `analysis/score_cell.py` |
| sign eligibility | features with |φ*| ≥ 0.05 max|φ*| | `analysis/metrics.py` (`SIGN_EPS`) |
| RBO | p = 0.9, depth 3 (extrapolated) | `analysis/metrics.py` |
| H1 pass | MAE ≤ 0.05 | `analysis/h1h2_summary.py` |
| H2 / E4a pass | bootstrap CI over cells excludes 0 and |ρ_S| ≥ 0.5 | `analysis/h1h2_summary.py`, `analysis/e4a_summary.py` |
| library check | |mean ks − mean lib| ≤ 0.05 and the same τ=0.9 label (top1, top3set, sign; j=−1,0,1) | `analysis/lib_check.py` |
| bootstrap | 2000 instance resamples (500 for certificate/escalation, 200 within-budget), fixed seeds | each script |

## Uncertainty of derived counts
Intervals in the files resample the 100 population instances (the units sampled from the test set); the repeats are simulation noise averaged inside r_i. Counts and shares *across cells* quoted in `numbers.md` (cells reached, share of rows where H1 holds, pass counts, shares within one doubling) are descriptive counts of a fixed set of 12 (main) cells and carry no interval; with 12 cells and 3 correlated datasets a claim about "cells in general" needs the dataset-level reading beside it. No multiplicity correction is applied: each (cell, claim, estimator) verdict is a separate descriptive statement, and the paper does not claim a family-wise level.

## numbers.json, numbers.md
One key per number the paper quotes (Table 1 facts, counts, headline effects), each with the file and filter it comes from; `numbers.md` states what each is. Produced by `analysis/paper_numbers.py` from the files above only.

## Not run / not computable
Reference-half ceiling (moot, exact reference); GMSC (OpenML 404) and Arrhythmia (2^279 coalitions); Slack Bayesian KernelSHAP and Shapley-bandit baselines; d>20 arm (see `numbers.md`).

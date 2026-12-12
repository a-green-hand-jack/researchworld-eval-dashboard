# results/ — schema of the result data

Everything here is written by `code/run/analyze_grid.py`, `analyze_mechanism.py`, `analyze_floor.py` (and the validation / background-study summaries) from the raw run
arrays; `code/README.md` gives the commands. Definitions of the criterion, verdicts, nulls and equal-cost alternative are in `code/PREREG.md` (frozen text + dated
"Changes"). **Files are written only from completed cells: `grid_manifest.csv` lists every planned cell as `run`, `partial` or `not run`; a figure or table must read it
and draw a cell that is not `run` as missing, never as zero.** A row of any file with `complete = 0` is a partial cell (instances still missing) and is not to be plotted as a result.

Common keys: `dataset` ∈ {german, pima, gmsc, acs, german_oh (column-level German, d = 61), arrhythmia (d = 261)}; `model` ∈ {lr, rf, xgb, mlp};
`explainer` ∈ {shap_default (the `shap` 0.51 KernelExplainer defaults: `nsamples="auto"`, `l1_reg="num_features(10)"`), shap_l1off (same, `l1_reg=False`)};
`protocol` ∈ {F (fixed K = 100 background, φ* exact for that background), R (each run draws its own K = 100 background; φ* uses a K_ref = 1000 background, 300 for German MLP)};
`m` = number of sampled coalitions; `rows_B` = **B**, mean number of rows passed to `predict` per run at that `m` (`B = (m+1)·100 + 1`); `is_default` = 1 at the last grid point,
which is the library default `min(2d+2048, 2^d−2)` (library-default B per cell: `grid_manifest.csv: default_rows`, `default_m`); `exact_by_construction` = 1 where the default
enumerates all coalitions (d ≤ 11), so its output is the exact value for the background (such rows are excluded from H1/H5 and from "stochastic cells"); `d` = number of
Shapley players (attributes; columns for german_oh/arrhythmia); `scale` = output scale the attributions are on (`logit` for LR, XGB margin, MLP; `prob` for RF), attributions are **not**
converted between scales; `ref_kind` = how φ* was computed (`exact_enum`, `exact_closed_form`, `exact_treeshap`, `converged_perm`); `auc` = held-out AUC of the primary model.

## The criterion (what `adequate` means)
A run is adequate for an instance if **Cap_3 ≥ 0.95** (Σ|φ*_i| over the run's own top-3 attributes ÷ Σ|φ*_i| over φ*'s top-3, `metrics.cap_k`) **and**
no material sign error (no attribute with |φ*_i| ≥ 10 % of ‖φ*‖₁ has a different sign in the run). An instance is adequate at a budget if ≥ 90 % of its R = 20 runs are adequate.
`frac_adequate` = share of instances adequate at that cell and budget. **CI recipe**: 95 % percentile bootstrap, 2000 draws, instances resampled with replacement within the
random and the boundary stratum (`analysis.boot_strat`, seed = fixed per row). **Verdict** (`analysis.verdict`): `sufficient` if `ci_lo ≥ 0.90`; `unreliable` if `ci_hi < 0.50`; `depends`
if the CI lies inside (0.50, 0.90); otherwise `borderline` (CI straddles 0.50 or 0.90). R = 20 for every instance (departure from the Brief's R = 10 → 20, recorded in PREREG).
The bootstrap resamples instances (not runs): it does not carry the uncertainty of the instance sample beyond the prepared 100 random + ≤ 100 boundary instances.

## Files
**`cell_summary.csv`** — one row per dataset × model × explainer × protocol × `m` (all instances pooled; the file Fig 2 reads). Columns:
`m, rows_B, secs (mean wall-clock s per run), is_default, exact_by_construction, n_inst, n_random, n_boundary, R, d, scale, ref_kind, auc, complete, n_inst_planned`;
main criterion: `frac_adequate, ci_lo, ci_hi, verdict`; variants (`frac_<v>`, `verdict_<v>`): `cap90, cap99` (threshold 0.90 / 0.99), `k1, k5, k10` (Cap_1, Cap_5, Cap_10),
`p50, p99` (instance-probability 0.50 / 0.99), `caponly` (no sign condition), `ov3` (identical top-3 set), `rbo` (RBO(p=0.9) ≥ 0.9), `l2` (secondary explanation-level criterion
rel-L2 ≤ 0.10 in ≥ 90 % of runs, with `frac_l2_lo, frac_l2_hi`); `robust` = 1 if the verdicts of main, cap90, cap99, k1, k5, p50, p99 agree;
`tail10_mean_p` (mean per-instance adequacy probability of the worst 10 % of instances), `mean_p_inst`;
**nulls** (budget independent, same value on every row of a cell): `null_global_frac_adequate` (share of instances whose Cap_3 ≥ 0.95 when the *global* ranking, mean |φ*| over the instance
pool, replaces the run — Cap-only, compare with `frac_caponly`), `null_global_mean_cap3`, `null_random_mean_prob_cap3_pass` (probability that a random ranking reaches Cap_3 ≥ 0.95),
`null_random_frac_adequate`, `null_global_adequate_and_run_adequate_caponly` (= `frac_caponly`, the run-level comparator of the global null);
**equal-cost alternative** (average of j independent runs at m/j coalitions, total rows ≈ `rows_B`; present where m/j is a grid point): `eqcost2_*` and `eqcost4_*` with
`frac_adequate, ci_lo, ci_hi, verdict, rows (total rows), n_avg (number of averaged runs per instance, R//j)`; `eqcost_frac_adequate` = `eqcost2_frac_adequate` (alias);
metric means over instances × runs: `cap1, cap3, cap5, cap10, top1, ov3, rbo, cos, rel_l2, cos_res, rel_l2_res` (`*_res` after removing the leading attribute of φ* from both vectors), `sign_err`
(share of runs with a material sign error); run-to-run reproducibility between disjoint run pairs (runs 0/1, 2/3, …): `rep_top1, rep_ov3, rep_rbo, rep_cap3`;
decomposition of the error of one run (C6, protocol F columns): `c6_noise_rel` (run-to-run SD / ‖φ*‖), `c6_bias_rel` (error of the 20-run mean after subtracting the noise²/R share),
`c6_total_rel` (mean rel-L2 of one run), `c6_cap3_of_repeat_mean` (Cap_3 of the 20-run mean); `median_margin_over_se_oracle`;
shap_default protocol F cells with a φ_lim run (stochastic default cells): `lim_n_inst, lim_m, lim_frac_adequate, lim_ci_lo, lim_ci_hi, lim_verdict` (the same criterion with φ_lim, the mean of 3
runs at 8× the default coalitions, as the target), `lim_vs_star_frac_adequate, lim_vs_star_cap3, lim_vs_star_rel_l2` (φ_lim itself judged against the exact φ*), `lim_runtorun_rel_spread` (mean over the φ_lim instances of ‖a−b‖/‖mean‖ between two independent runs at the φ_lim budget: how noisy the 3-run average φ_lim itself is), `eqcost2_lim_frac_adequate`.

**`cell_summary_by_stratum.csv`** — the same keys with `stratum` ∈ {random, boundary} (boundary = held-out rows with predicted probability in [0.3, 0.7]); columns `frac_adequate, ci_lo,
ci_hi, verdict` and the same four with suffixes `_l2, _cap99, _caponly`; `null_global_frac_adequate`; `eqcost2_frac_adequate, eqcost2_ci_lo, eqcost2_ci_hi, eqcost2_verdict`.
Verdicts are computed within the stratum (CI over that stratum's instances). Pooled rows are not a weighted mix of strata: the pool has about equal numbers by construction.

**`instance_results.parquet`** (zstd) — one row per dataset × model × explainer × protocol × `m` × instance (`inst` = row index in the held-out split): `stratum` (0 random, 1 boundary), `prob`
(model's predicted probability), `p_adequate` (share of the 20 runs adequate), `adequate` (≥ 0.90), `p_adequate_l2`, `mean_cap3/top1/rbo/cos/rel_l2/cos_res/rel_l2_res/cap10`, `null_global_cap3`,
`n_material` (attributes with |φ*_i| ≥ 10 % of ‖φ*‖₁), and the instance-level margin/SE quantities:
*oracle*: `margin_oracle = |φ*|_(3) − |φ*|_(4)` and `se_pooled` = pooled SD over the 20 runs (at that `m`) of the top-4 attributes of φ* (square root of the mean variance), ratio = `margin_oracle/se_pooled`;
*observable single-run margin* `margin_obs_single` = mean over runs of the single run's own gap `|φ̂|_(3) − |φ̂|_(4)`;
*observable split-half* (needs two runs at m/2, hence only where m/2 is a grid point): the "split-half run" is the mean of runs a and b at m/2 (equal cost with one run at m),
`SE_i = |a_i − b_i| / 2`, pooled over the top-4 attributes of the split-half run (root mean of squares); `eqcost2_margin_obs` (gap of the split-half run, mean over the 10 pairs),
`eqcost2_se_splithalf`, `eqcost2_ratio_obs` (median over the 10 pairs of gap/SE) and the outcome that goes with it `eqcost2_p_adequate` (share of the 10 split-half runs adequate for that instance).

**`cell_curves.csv`** — one row per cell (dataset × model × explainer × protocol): `B_for_50pct, B_for_90pct, B_for_99pct` (smallest `rows_B` on the grid with `frac_adequate` ≥ that level;
`*_censored` = 1 and the value empty if the grid never reaches it: the true value is above the largest budget run), `inst_B90_m_q10/q50/q90` (quantiles over instances of the smallest `m` with
p_adequate ≥ 0.90; `inf` = censored), `share_inst_censored`, `h2_B90_spread_ge10` (H2: 90th/10th percentile ratio ≥ 10), `h2_slope_1mCap3`, `h2_slope_relL2` (log–log slope of mean error against m over
grid points with positive error), `h1_global_top3_same_pair_share` (share of disjoint run pairs at the library default whose global top-3 attribute sets, mean |φ̂| over instances, coincide),
`default_stochastic` (1 if d > 11). **H1 and H5 denominators are the stochastic default cells only** (`default_stochastic = 1`).

**`decomposition.csv`** — C6, protocol R vs F at the same `m` (cells with both): `target_shift_rel` (‖φ*_R − φ*_F‖/‖φ*_F‖), `err_rel_F`, `err_rel_R` (root of mean squared rel-L2 error of one run),
`background_excess_rel` (root of the excess of squared error of R over F, floored at 0), `cap3_F, cap3_R, adequate_F, adequate_R` (share of instances adequate), and the same three losses in one metric (1 − Cap_3, mean over instances × runs): `loss3_F` (F run vs φ*_F), `loss3_R` (R run vs φ*_R), `loss3_target_shift` (φ*_R as an estimate of φ*_F and the reverse, averaged), each with `*_tail10` (mean of the worst 10 % of instances).

**`grid_manifest.csv`** — every planned cell, `status` ∈ {run, partial, not run}; for run/partial: `n_inst, n_inst_planned, n_failed_runs` (runs with a non-finite attribution, counted as inadequate, PREREG (l)), `R, d, grid_m` (space-separated `m` grid), `default_m, default_rows`
(library-default budget in rows), `seqR_decision_changed_share, R10_only_decision_changed_share` (share of instance × budget decisions that the cheaper rule "R = 10, extended to 20
within 0.15 of the 0.90 line" / "R = 10 only" would have flipped; diagnostic of the R = 20 departure).

**`mechanism_auroc.csv`, `mechanism_bins.csv`, `variance_attribution.csv`** (claim C3) — AUROC of margin/SE (oracle, and observable split-half) against confidence |2p−1|, d and model class for "instance inadequate at
this budget" (rows below the library default, protocol F, Tier-1 explainers, cells that enumerate at the default excluded), with clustered-bootstrap CIs (instances resampled within cell, 500 draws; 200 for the
sub-scopes), within-cell × budget AUROCs, failure rate by margin/SE bin (for Fig 4), and McFadden pseudo-R² of each factor alone and dropped from the full logistic model.

**`mechanism_after_budget.csv`** (C3, `experiment-repo`#6 item 3) — nested logistic models of "instance inadequate" on all budgets below the default (protocol F, Tier-1 explainers, cells that enumerate excluded; oracle margin/SE; features standardised, in-sample): `model, auroc, mcfadden_r2, n_rows, fail_rate`, and rows "gain of margin/SE: [full] − [base]" with 95% CIs (`auroc_lo/hi, r2_lo/hi`; 100 draws, instances resampled within cell). Budget is `log2(rows B)` or `log(m/d)`; controls are model, dataset and explainer dummies. `mechanism_auroc.csv` carries the scores `budget log2(rows B)` and `budget m/d` beside the preregistered comparators, and `margin_minus_budget, *_lo, *_hi, budget_comparator` on the margin/SE row (difference of AUROC from the better budget score; `best_alt` is still taken among confidence, d and model class).

**`l2_threshold_curve.csv`** (`experiment-repo`#6 item 2) — explanation-level adequate fraction at rel-L2 tolerance `tol_rel_l2` ∈ {0.10, 0.20, 0.30} (a run is adequate if rel-L2 to φ* ≤ tol, an instance if ≥ 90% of its 20 runs are; no sign condition), protocol F, one row per cell × tolerance × budget (all budgets of the d > 11 cells, `is_default` = 1 for the library default; the default only for the other cells; `default_stochastic` marks d > 11): `frac_adequate, ci_lo, ci_hi, verdict` (same stratified bootstrap and rule as `cell_summary.csv`), `n_inst, median_rel_l2`.

**`ownbg_summary.csv`** (`experiment-repo`#6 item 1; protocol R split) — per dataset × model × explainer (`shap_default`, `shap_l1off`) × R budget `m`: `frac_adequate_own, ci_lo_own, ci_hi_own, verdict_own` = runs scored against the exact attribution of the game of their own K = 100 background (sampler part only), `*_ref` = the same runs against φ*_R of the K_ref = 1000 reference (sampler + reference error, as in `cell_summary.csv`, same first `n_inst` instances), `mean_1mcap3_*`, `median_relL2_*`, and `mean_relL2_own_vs_ref` = distance of the own-background exact attribution from φ*_R (the size of the background-sampling shift, relative L2, mean over runs). German MLP absent (d = 20: no exact attribution per run at this cost). Checks and exact-method choice: PREREG (m).

**`validation_summary.csv`** (Table 2, C1) — the stored references against an independent computation: `check` ∈ {core (closed form / TreeSHAP vs full enumeration, d ≤ 12, all prepared instances), enum20 (stored d = 20
reference vs full 2^20 enumeration, first N instances), conv (MLP `converged_perm` reference vs independent re-run: agreement of two estimates)}; `max_abs_diff, median_rel_l2, max_rel_l2, min_cap3, share_cap3_ge_095, max_sign_err`.
**`validation_estimators.csv`** — protocol-F cells with an exact reference: error of the library explainers against it per budget (`rel_l2, cap3, sign_err, frac_adequate, ci_*, verdict`; copied from `cell_summary.csv`).
**`bgstudy_summary.csv`** (C5b) — exact Shapley values of the same game under 20 independent K-row backgrounds, K ∈ {10, 50, 100, 500}, first N prepared instances; the draws play the role of runs: per K and `reference`
(`vs_stored_R`: against φ*_R of the cell, `vs_draw_mean`: against the mean of the 20 draws): `rel_l2, cap3, sign_err, frac_adequate, ci_lo, ci_hi, verdict, pair_rel_l2` (mean relative L2 distance between two draws).

**Seed floor (C5)**: `floor_summary.csv`, `floor_instances.csv.gz` — explainer noise at the library-default budget vs the change of the attribution from retraining the model with another seed
at equal accuracy (20 retrain seeds on a 90 % training subsample, first N prepared instances of the cell; per-instance values in the gz file). Because the default enumerates for d ≤ 10 (noise ≈ 0 by construction), the files also carry the noise loss at the common budget m = 128: `mean_noise_loss_m128`, `share_noise_le_floor_m128` (with its instance-bootstrap 95 % CI `ci_lo_m128`, `ci_hi_m128`, same recipe as `ci_lo`/`ci_hi`), per instance `noise_loss_m128`; `m_common` = 128.

**`hypotheses.csv`** (H1–H5) — long form `hypothesis, quantity, scope, value, detail`; written by `code/run/analyze_hypotheses.py` from `cell_summary.csv`, `cell_curves.csv`, `mechanism_auroc.csv` and `floor_summary.csv` only (H1/H5 over the stochastic default cells of Changes (d); H4 as reworded in Changes (j)).

*Pilot or test files are never delivered here.* `D` in the paper's design (d-confounding): d varies across datasets and within German (d = 20 vs 61) and Arrhythmia; it cannot be separated from
the dataset outside German — see the Limitations note in the wiki.


## Compute

What it cost to produce the delivered results. Each figure says what it was computed from. The per-job and per-cell data are in `compute_timing_log.csv`, `compute_by_cell.csv`, `compute_by_stage.csv` and `compute_probe_check.csv` (this directory). They are written by `code/run/compute_report.py`, `compute_summary.py`, `compute_probe_check.py` and `timed.py` (re-timing: `timing_campaign.sh`).

**Hardware.** CPU only, no GPU. Every job used one core of a shared 40-CPU host (Intel Xeon Gold 6230, 2.1 GHz; `OMP_NUM_THREADS=1`) in the world's `local-compute` container, with a memory limit of 4–16 GB set per job. The original runs shared the host with other work (load about 35 on 40 CPUs); the figures below are CPU time unless stated.

**Project total: 108.95 CPU-hours** (stage table below, pilot included). It took about 40 hours of elapsed time (2026-12-05 to 2026-12-07) because many jobs ran in parallel. The total excludes runs that were lost or repeated and not recorded (below) and the roughly 15 CPU-hours of the re-timing campaign itself.

| stage | jobs | CPU-hours | longest single job (h) | peak memory per job (MB) | from |
|---|---|---|---|---|---|
| 1 repeat-run grid (21 cells, protocols F and R, R = 20) | 152 | 72.80 | 2.50 | 1425 | recorded per-run seconds, 57 stalled calls removed |
| 0 prepare cells (22 cells) | 22 | 3.12 | 1.36 | 841 | re-timed |
| 2 φ_lim (9 cells with d > 10) | 9 | 8.56 | 2.43 | 12809 | recorded per-run seconds |
| 3 reference validation (incl. German MLP 155-instance re-run) | 14 | 2.48 | 0.72 | 599 | re-timed |
| 4 background study (German, GMSC × 4 models) | 7 | 5.70 | 3.60 | 626 | re-timed; German MLP from its job record |
| 5 retrain-seed floor (20 seeds) | 17 | 10.98 | 1.13 | 841 | re-timed one 5-seed block × 4 (scaled) |
| 4b, 6–11 analysis scripts (one pass) | 8 | 0.09 | 0.06 | 630 | re-timed |
| 10 own-background protocol R (15 cells × 2 explainers) | 30 | 4.78 | 0.86 | 855 | re-timed |
| pilot (German, 16 instances; recorded seconds) | – | 0.43 | 0.00 | – | recorded per-run seconds |
| **total** | 259 | 108.95 | 3.60 | 12809 | sum |

How each figure was obtained:
- **Stages 1 and 2** are sums of the per-run explainer seconds recorded in the delivered run files (`runs/*.npz`, `lim/*.npz`; shape instance × budget × repeat), i.e. the wall-clock of the `explain` calls inside the original jobs. They do not include model training, reference computation or file writing. Their peak memory comes from re-running small parts: stage 1 the 18-cell probe (one instance per protocol-F `shap_default` cell), stage 2 one instance of Arrhythmia LR, German RF and German one-hot RF. Peak memory of the Arrhythmia φ_lim is 12.8 GB; the original job was killed at 6 GB and re-run with 16 GB (the CPU time of the killed attempt was not recorded).
- **Stages 0, 3, 4, 4b/6–11 and 10** were re-timed: the delivered command of each job was re-run single-core by `timed.py`, which records wall, CPU and peak RSS (122 jobs, all exit code 0). The table gives CPU seconds. Wall time equals CPU time to within noise except on a few loaded runs (e.g. German RF seed floor: wall 1862 s, CPU 1046 s). The German MLP background study (50 instances, merged from parts, about 3.6 h) was not re-run; its figure is from its original job record.
- **Stage 5**: one 5-seed block per cell was re-timed and scaled to 20 seeds (× 4; German LR: two measured blocks, each × 2; German MLP: one seed × 20; 16 cells). The "longest job" column is the delivered job size (5 seeds).
- **Pilot**: 0.43 CPU-hours of recorded per-run seconds (0.39 in the kept pilot runs, 0.04 in superseded ones).

**The main grid costs 72.8 CPU-hours, not the 200+ one gets from the raw sum.** The recorded per-run seconds of stage 1 add up to 224.5 h, but 57 single `explain` calls (in 11 of the 21 cells) lasted 2.6–3.3 h each, whereas the same call, repeated alone, takes between about 10 s and 90 s. These are pauses of the job or host, not computation; together they make 151.7 h of the raw sum. `compute_by_cell.csv` lists both sums per cell (`cpu_hours`, `cpu_hours_excl_stalls`, `n_stalls`). A call counts as a stall if it took more than 10 × the median of its budget and more than 60 s; its excess over that median is subtracted. By protocol and explainer, raw → without stalls: F/`shap_default` 87.09 → 30.25, F/`shap_l1off` 81.36 → 31.68, R/`shap_default` 28.17 → 5.54, R/`shap_l1off` 27.91 → 5.34. Cross-check: the first instance of every protocol-F `shap_default` cell was re-run alone with the same seeds (`compute_probe_check.csv`). Over the 17 cells without a stall in that instance, the recorded time is 485 s and the re-timed 471 s (ratio 1.03; per-cell ratios range from 0.24 to 2.8, each being one instance on a shared host, so only the aggregate is informative). The ~24 h in the planning notes (`resources.md`) was an estimate made before the runs; it is not a measurement and is lower than the measured total.

**How the budgets were chosen.** Budgets m (coalitions per explanation; B = (m + 1)·K + 1 rows passed to `predict`, K = 100) form a doubling grid from 8–32 up to the `shap` library default, 2d + 2048 coalitions capped at 2^d − 2 (d = 8: 8…254; d = 10: 16…1022; d = 20: 32…2088). In the pilot (German, first 16 instances) a grid up to 4096 coalitions cost much and added nothing, and a lower end was needed for d = 20 (`PREREG.md` §0). R = 20 repeats per instance and budget, for every instance: the grids at d ≤ 10 were affordable at 20, and the stored runs let the sequential 10-then-20 rule be emulated exactly (`PREREG.md` change (b)); with 20 repeats, instance adequacy at P ≥ 0.90 has resolution 0.05 (at most 2 failed runs of 20). Instance counts per dataset × model: up to 100 random plus up to 100 held-out instances with predicted probability in [0.3, 0.7], fewer where the pool is small (German 155–200, Pima 135–148, GMSC and ACS 200, Arrhythmia 120), which gives a CI half-width of at most about 0.07 on the adequate fraction near 0.9 (`PREREG.md` change (b)). Protocol R runs on the first 100 instances at 3 budgets per dataset. The other stages were sized for what they have to resolve: background study K ∈ {10, 50, 100, 500} with 20 backgrounds on 50 instances (German, GMSC); own-background protocol R on 100 instances; seed floor on 100 instances with 20 candidate seeds (those within |ΔAUC| ≤ 0.01 are kept; `PREREG.md` §4).

**Not in the total.** The Arrhythmia φ_lim attempt killed at 6 GB (above) and early test runs of the code on small subsets were not recorded. One re-timing job failed 8 s after start with a setup error (own-background run of ACS XGB, `shap_default`) and was re-run; its row is not in the log.

**Files added by this section.** `compute_timing_log.csv` (stage, label, rc, wall_s, cpu_s, maxrss_mb: one row per re-timed job); `compute_by_cell.csv` (stage, cell, explainer, protocol, n_runs, cpu_hours, cpu_hours_excl_stalls, n_stalls, max_run_secs, n_chunks, max_chunk_hours: recorded explainer time of stages 1–2); `compute_by_stage.csv` (the table above, with a `how` column); `compute_probe_check.csv` (cell, recorded_s, retimed_s, ratio, n_stalls).

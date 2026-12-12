# Reproduction notes

Everything in `results/` is computed by the code in `code/` from synthetic graphs, two public real graphs and the seeds below.
Nothing is copied from the literature. CPU only. The figure and table scripts are described in the last section.

## 1. Environment

Python 3.11.2, CPU only. Pinned versions in `code/requirements.lock`: numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0,
scikit-learn 1.9.1, networkx 3.6.1, matplotlib 3.11.2. Every script sets one thread per process (`OMP_NUM_THREADS=1`); runs are independent.

```
pip install -r code/requirements.lock
export PYTHONPATH=$PWD/code/src
```

## 2. Data

No experimental data is used: treatments are randomised by the code and outcomes are generated from the interference mechanisms.
Only graphs are needed. Synthetic families (SBM, ER, BA, WS, degree-corrected SBM) are generated in `code/src/gate/graphs.py`.
Two real graphs go in `code/data/raw/` (create it) and are checked against a hash on load:

| file | source | sha256 |
| --- | --- | --- |
| `socfb-Stanford3.zip` | Network Repository, `https://nrvis.com/download/data/socfb/socfb-Stanford3.zip` (Traud, Mucha, Porter 2012; CC BY-SA) | `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d` |
| `facebook_combined.txt.gz` | SNAP ego-Facebook, `https://snap.stanford.edu/data/facebook_combined.txt.gz` (McAuley, Leskovec 2012) | `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7` |

The loader raises an error on a hash mismatch. The directory can be moved with `GATE_RAW=<dir>`.
Real graphs are reduced to their giant component; mean degree is set by independent edge thinning (`graphs.thin`), so the thinned graphs also differ in size and clustering, and the tables carry `n`, `d`, `clustering_coef`, `dmax`.

## 3. Seeds

One master seed, `20261125`, in `code/scripts/grid.py`. Every random stream is seeded from `(master seed, graph family, n, d, graph draw index, run tag, role)`
with role in {graph, pilot, assign}, so a run's result does not depend on how the runs are split into shards or on the order they are run.
Synthetic cells: 10 graph draws x 300 assignments = 3000 assignments per run, bootstrap (B = 100) on the first 30 assignments of each graph.
Real graphs: 1 graph x 3000 assignments, bootstrap on the first 300. The grid was frozen in `code/ANALYSIS_PLAN.md` before the runs; later runs are extensions and are labelled as such in the tables.

## 4. Commands

All commands run from `code/`; `OUT` is any scratch directory. A run writes `<run id>.pkl` (raw arrays, up to about 10 MB each; about 1.7 GB for everything including the reruns, so the raw files are not delivered) or `<run id>.degenerate.json`.
Finished runs are skipped, so a command can be repeated.

```
python scripts/grid.py list                          # the frozen run list (104 runs) and the extension lists
python scripts/grid.py run  SHARD NSHARDS OUT/raw    # Tier G/O frozen grid (SHARD = 0 .. NSHARDS-1; any NSHARDS)
python scripts/grid.py runA SHARD NSHARDS OUT/rawA   # Tier A (14 runs: lasso, ridge, random forest, gradient boosting, adaptive-threshold Hajek)
python scripts/grid.py runX|runF|runG|runZ SHARD NSHARDS OUT/rawX|rawF|rawG|rawZ   # extensions: cluster designs, fine grid, other graphs, extra noise
python scripts/grid.py runS SHARD NSHARDS OUT/rawS   # frozen-grid subset rerun with the extra functional (estimated spillover share)
python scripts/grid.py runP SHARD NSHARDS OUT/rawP   # fine p grid (SBM, d = 20) for mechanisms (c) and (g)
python scripts/grid.py runD SHARD NSHARDS OUT/rawD   # rerun of the original cells (119 runs) with the cubic-curvature arrays used by the interval check (P6) and the P7 fit
python scripts/grid.py runC SHARD NSHARDS OUT/rawC   # confirmatory block for P6/P7 (conf_*: SBM, Holme-Kim, log-normal configuration model; new seeds, mechanisms (a)-(h)); run only after the P6/P7 freeze
python scripts/grid.py runH SHARD NSHARDS OUT/rawC   # the same block, extreme p (0.1, 0.9) on SBM; written to the same directory
python scripts/grid.py runL SHARD NSHARDS OUT/rawL   # SBM d = 5, p = 0.5 with a baseline spillover share s = 0.02 and 0.05 (break-even share, claim C4)
python scripts/grid.py runN SHARD NSHARDS OUT/rawN   # light replay of the frozen-grid, extension and confirmatory runs (same seeds) that adds SNIPE(1), SNIPE(2), corner-cell counts and the exact expected SNIPE bias; dm, Hajek, chin and bz are bit-identical to the originals
python scripts/grid.py runE SHARD 5 OUT/rawE         # five replicate runs (new seeds) of the ER runs at p = 1/2, d = 5, 20, 80, all mechanisms; check of the ER misses of the exact prediction (0.43 CPU hours, not in cpu_hours.csv)
scripts/aggregate_all.sh OUT                         # all tables into OUT/tables
python scripts/export_results.py OUT/tables results  # copy tables and write their .meta.json
```

Run time as recorded in the raw files (wall-clock of each run, on a host shared by several jobs, so an upper bound; one CPU per run). `results/cpu_hours.csv` has the same sums per block (`analysis/cpu_hours.py`), with the longest single run:

| block | runs | CPU-hours |
| --- | --- | --- |
| frozen Tier G/O grid (`raw`) | 99 (+5 degenerate designs) | 4.25 |
| frozen runs rerun with the extra functional (`rawS`) | 78 | 2.83 |
| Tier A (`rawA`) | 14 | 3.33 |
| extension X (cluster designs, DC-SBM, baselines) | 18 (+1 degenerate) | 0.82 |
| extensions F, G, P, Z (fine s grid, convex mirror, fine p grid, low baseline) | 3, 5, 6, 4 | 0.15, 0.08, 0.11, 0.15 |
| rerun with the cubic-curvature arrays (`rawD`) | 119 | 5.94 |
| confirmatory block (`rawC`) | 33 | 1.27 |
| extension L (`rawL`) | 1 | 0.02 |
| total | 380 | 18.95 |
| SNIPE replay (`rawN`; same cells again, not counted in the total above) | 167 (+6 degenerate designs) | 6.68 |

Aggregation (`aggregate_all.sh`, including the bias prediction, the P6 and P7 analyses and the claims tables) took about 28 minutes on 4 CPUs (1691 s) on a loaded host (the last full run); the longest single run takes 35 minutes (Tier A).

## 5. Script to table map

| script | writes (in `results/`) |
| --- | --- |
| `analysis/make_cells.py` | `cells.parquet`, `ratios.parquet` |
| `analysis/make_draws.py` | `draws.parquet` |
| `analysis/predict_bias.py` | `bias_prediction.csv` |
| `analysis/make_diag.py` | `diag_rows.parquet`, `diag_cells.parquet`, `diagnostic.csv`, `diagnostic_groups.csv`, `acceptance.csv`, `within_cell.csv`, `variance_components.csv`, `bias_reference.csv`, `cv_benchmark.csv`, `diagnostic_absolute.csv` |
| `analysis/make_tierA.py` | `tierA_cells.csv` |
| `analysis/make_calibration.py` | `calibration.csv` |
| `analysis/cluster_quality.py` | `cluster_quality.csv` |
| `analysis/check_rerun.py` | `check_rerun.csv` |
| `analysis/explain_cells.py` | `exposure_spread_d.csv`, `b_dispersion.csv` |
| `analysis/why_curvature.py` | `why_curvature_cells.csv`, `why_curvature_summary.csv` |
| `analysis/or_fit_check.py` | `or_fit_check.csv` (re-simulation of the core cell with a fresh seed; not part of `aggregate_all.sh`) |
| `analysis/claims.py` | `claims/c1_exponents.csv`, `c1_*`, `c2_*`, `c3_*`, `c4_*`, `c5_cluster.csv`, `c6_verdict.csv`, `c7_*`, `c8_*`, `tierA_summary.csv`: reductions of the tables above, one file per claim of the study (see the docstring of the script) |
| `analysis/p6_interval.py` | `p6/p6_original_*.csv`, `p6/p6_confirmatory_*.csv`, `p6/p6_cells.csv.gz`, `p6/p6_frozen.json` (the frozen kappa-hat, recorded before the confirmatory block was run): the sensitivity interval, its coverage and width against the controls, the threshold-and-prediction check |
| `analysis/p7_confirm.py` | `p7/p7_original_cells.csv`, `p7_cells.csv`, `p7_groups.csv`, `p7_confirmatory.csv`, `p7_frozen_coefficients.csv` (refit on the original cells, compared with the committed recorded coefficients `p7_frozen_coefficients_recorded.csv`) |
| `analysis/make_diag.py` (sensitivity) | `bias_target_half.csv`: part (ii) of the diagnostic with the other half of the assignments as the bias target |
| `analysis/c2_miss_sizes.py` | `claims/c2_miss_sizes.csv`: size of the miss between the predicted and the measured bias in Monte Carlo standard errors, per mechanism |
| `analysis/c9_paired.py` | `claims/c9_paired_ratio.csv`: paired RMSE ratio of each learner to the OLS estimator with a bootstrap interval over cells and graph draws |
| `analysis/c4_lowshare.py` | `claims/c4_breakeven_d5_lowshare.csv`, `c4_breakeven_d5_lowshare_logratios.csv`: break-even share at d = 5 with baseline spillover share 0.02 and 0.05 |
| `analysis/cpu_hours.py` | `cpu_hours.csv` |
| `analysis/cell_sets.py` | `claims/cell_sets.csv`: name, definition and count of each set of cells behind a pooled number (1257, 1224, 1290, 1292, 2178, 2299, 1440, 1974, 1800, ...) |
| `analysis/c2_r2_bound.py` | `claims/c2_pred_r2.csv` (within-mechanism R² of the exact prediction), `c2_pred_outside.csv` (cells outside the interval by mechanism, n, graph, d, p, baseline), `c2_pred_bound.csv` (bound with the true curvature, mechanisms (c), (g)) |
| `analysis/c2_baseline_bias.py` | `claims/c2_baseline_bias.csv`: measured Chin bias with degree- and community-correlated baselines against iid on the same cells |
| `analysis/c1_noise_ratio.py` | `claims/c1_noise_ratio.csv`: σ²L/n over the realised variance (the noise share) |
| `analysis/c2_z_by_n.py` | `claims/c2_z_by_n.csv`: z = (exact predicted bias, finite-n centring, - measured bias)/MC-SE of the (a)-(f) cells by nominal n, graph family, p, d and mechanism: mean with its SE, SD with a chi-square interval, share beyond 2 SE (diagnosis of the cells outside the interval) |
| `analysis/degree_cv.py` | `snipe/degree_cv.csv`, `claims/c2_er_rep_degree_cv.csv`: degree CV and the shares of units of degree 0, <= 1, <= 2 of every graph draw of the Bernoulli runs, regenerated from the run configurations with the seeds of `sim.run_config` (the mean degrees equal the recorded `dbar`) |
| `analysis/snipe_identity_cv.py` | `snipe/sn_identity_cv_cells.csv`, `sn_identity_cv.csv`: exact expected SNIPE(1) bias minus the exact population-OLS bias of the Chin regression ((c), (d), (g)) and the measured SNIPE(1) - Chin bias ((c), (d), (g), (h)) against the degree CV of the run; group medians and run-clustered regressions (linear and log-log), share of residuals beyond 3 MC-SE; Bernoulli, s > 0, noise multiple 0.5 |
| `analysis/c2_er_check.py` | `claims/c2_er_by_run.csv`, `c2_er_replicates.csv`, `c2_er_cells_by_d_p_mech.csv`, `c2_er_rep_bias_prediction.csv`: z of the exact prediction on ER per run (the unit of replication: the runs of one d share graphs and random streams across p), original runs against five replicate runs with new seeds (`grid.py runE`), with the share of low-degree units |
| `analysis/c2_er_degree_sets.py` | `claims/c2_er_degree_sets.csv`: realised mean degree and degree CV of the original ER graph set and of the five replicate sets, by d (from `snipe/degree_cv.csv` and `claims/c2_er_rep_degree_cv.csv`; run by `scripts/aggregate_all.sh`) |
| `analysis/m2_quadratic.py` | `claims/m2_quadratic_cells.csv`, `m2_quadratic_slopes.csv`: exploratory, after results; the curvature floor from per-arm quadratic fits beside the cubic one on a fresh simulation of (a), (c) (SBM n = 3000, d = 5, 20, 80, p = 1/2, 5 graphs x 100 assignments per cell, noise multiples 0 to 4) and the slopes against d and the noise SD |
| `analysis/p6_interval.py` (known curvature) | `p6/p6_original_known_curvature.csv`, `p6_confirmatory_known_curvature.csv`: exploratory; the interval with the true curvature given (kappa = 1/4, 1/2, 1) on (c), (g), with equal-width controls |
| `analysis/snipe_cells.py` | `snipe/snipe_cells.parquet`, `snipe_graph_ss.parquet`: one row per cell with SNIPE(1), SNIPE(2) (clustered SNIPE(1) under cluster designs), Hajek q = 1, Chin and DM, the exact expected SNIPE bias from the realised degrees (closed-neighbourhood mass of W^k for (e)), the corner-cell sizes N1, N0 and the observed counts; per-graph sums of squared errors for the paired bootstrap |
| `analysis/snipe_claims.py` | `snipe/sn_unbiased.csv`, `sn_miss.csv`, `sn_ratio.csv`, `sn_sd.csv`, `sn_wins.csv`, `sn_wins_vs_comparators.csv`, `sn_identity.csv`, `sn_crossover.csv`, `sn_crossover_cells.csv`, `sn_crossover_nonestimable.csv`: unbiasedness check, miss against the exact bias, paired RMSE ratio to the Chin regression (two-stage bootstrap), SD ratio, where SNIPE wins (and whether the regression and SNIPE beat DM and Hajek in those cells), SNIPE(1) - Chin bias identity, corner-cell crossover rule scored against the majority class and N1, N0 >= 20 (docstring has the population) |
| `analysis/check_rerun.py` (rerun D) | `check_rerun_D_raw.csv`, `_rawX.csv`, `_rawZ.csv`: arrays of the original runs against the rerun D |

Each table has a `<name>.meta.json` with the script, the commit of the code that computed it, the seed, the number of draws and the date.
Column definitions are in the docstrings of the scripts: `agg.py` (errors and variance components), `make_cells.py` (cell metrics and coverage), `make_diag.py` (diagnostic and acceptance rule).
Errors are `(tau_hat - tau)/tau` with `tau` the realised global effect on that graph draw; `sigma` is the noise standard deviation as a multiple of the standard deviation of the noise-free outcome; `sigma` = 2 and 4 are extensions.

## 6. Checks

* **Unchanged defaults.** The `bz` rerun (`runS`) adds one functional to every run. `results/check_rerun.csv` shows that for all 78 reruns every array of the original run (signal, noise, weights, outcome-regression fit, standard errors, assignment exposures, true effects) is bit-identical. The tables use the rerun for the runs that have one, so each run enters once.
* **Null check.** With a correct specification and no noise the estimator error is zero to machine precision (`calibration.csv`, `null_check_error`).
* **Exact decomposition.** Every regression estimator is a linear functional `w'y`, so variance is split exactly into base, misfit, noise and cross terms; the shares in `cells.parquet` sum to one.
* **Rerun D is the original.** `results/check_rerun_D_raw.csv`, `_rawX.csv`, `_rawZ.csv`: for every original run the signal, noise, weights, fit, standard errors, exposures and true effects of rerun D are bit-identical to the original arrays, so the P6/P7 analyses on the original cells use the same draws as every other table.
* **Frozen values are the recorded ones.** The kappa-hat of the interval (`p6/p6_frozen.json`) and the P7 coefficients (`p7/p7_frozen_coefficients.csv`) are recomputed from the original cells only; `p7/p7_frozen_coefficients_recorded.csv` holds the values committed before the confirmatory block was run (commit 4d4d065 of the analysis history), and the aggregation compares the two (both equal).

## 7. Departures from the plan and the brief

* The Tier-G grid was run as frozen. CMP (panel outcomes) was dropped, the adaptive-threshold Hajek estimator is a simplified version, no graph neural network was run and the cluster Horvitz-Thompson estimator was not implemented. These were agreed with the owner of the study design.
* Graph families are plain SBM and (as an extension) degree-corrected SBM; Louvain clusters are used for cluster designs.
* **Degenerate cluster designs.** A cluster-randomised design needs at least 4 clusters. Louvain at resolution 0.3 returns one cluster on the synthetic graphs tried (ER, BA, SBM at d = 5, 20, 80, and the weak-community SBM), so no cluster design exists and the run is skipped (the real graphs do give clusters at 0.3); `results/cluster_quality.csv` lists the cluster counts, sizes, modularity and the probability that all clusters get one arm. Resolutions 1 and 3 and the planted partition were run instead. The cluster guard was added after the first launch of some shards: jobs started before it hung on the degenerate designs (no output for about 30 minutes) and were stopped and restarted with the current code; finished runs are unchanged by this, since a run is determined by its seed and configuration alone.
* **The pre-registered score S is dominated by noise.** The spec-disagreement score S includes the noise part of the disagreement between specifications, so it mostly measures noise, not misfit. The noise-adjusted and noise-free variants are reported as exploratory in `acceptance.csv` (`variant` column). Only rows with `counted = True` enter the verdict.
* Part (i) of the diagnostic is judged on D*: cells whose misfit share of variance is at least 0.2, selected on the first half of the assignments and tested on the other half. D* with fewer than 2 families or fewer than 50 rows is too thin to decide.
* **P6 and P7 on the original cells are exploratory.** The interval and S_adj were specified after the first results; their rules and coefficients were frozen on the original cells (`p6_frozen.json`, `p7_frozen_coefficients_recorded.csv`) before the confirmatory block (`rawC`: SBM, Holme-Kim and log-normal configuration graphs, new seeds) was run. Only the confirmatory block is evidence in the sense of a pre-specified test; the tables `p6_original_*` and `p7_original_*` are reported as exploratory. kappa-hat for the second bound sits at the lower end of the grid ({0.25, ..., 64}); it is reported as "at most 0.25 (censored)" and an extension of the grid downwards is reported separately.
* **SNIPE and the corner-cell rule** were added after the frozen grid as a light replay of the same runs (`runN`; same seeds; the Chin, DM, Hajek and bz arrays are bit-identical to the originals, checked in `check_rerun.py`). SNIPE's variance is the SD over assignments (no standard error is computed). Under cluster designs only SNIPE(1) with clusters as units is defined (SNIPE(2) is not). Hajek q = 1 is called estimable in a cell when it is defined in at least 95% of the draws. The predicted-winner variants of the crossover (Chin SD in place of its predicted MSE, Kish effective sizes in place of N1, N0) are descriptive and not the rule that was scored. The M-hat from quadratic fits (`m2_quadratic`) and the interval with the curvature given (`known_curvature`) are exploratory and were run after the confirmatory results.
* **Extensions beyond the frozen grid:** the confirmatory block (runs C, H), the rerun D, and the low-share run L (s = 0.02, 0.05 at d = 5) were added after the frozen grid and the first results; none changes a frozen-grid table.

## 8. Access record

The published study that addresses this exact question was not searched for, opened or read at any point of the analysis.

## 9. Figures and tables

Owner: `figtab-repo`. The generators are in `figures/gen/` (`common.py`, `style.py`, `venue.json` shared; one script per figure or table). Each reads `results/`
(read-only, the analysis tables), computes no result of its own, and writes the PDF/TeX and the CSV of the plotted values. Figures are vector PDFs with Type 42 fonts, cropped
to the 5.5 in text width (`style.save`), and a check (`style.check_min_type`) stops a script if any text is below 8 pt. From the repository root, with the environment of section 1:

```
cd figures/gen
for f in fig1_regime_map fig3_bias_sd fig5_tiers fig6_cluster fig7_diagnostic fig9_coverage figA2_variance figA4_p figA8_robust; do python3 $f.py ../../results ..; done
for f in t1_mechanisms t2_acceptance t3_regime t4_p6_coverage t5_p6_curvature t6_snipe t7_crossover; do python3 $f.py ../../results ../../tables; done
```

| script | output | claim | reads |
| --- | --- | --- | --- |
| `fig1_regime_map.py` | `figures/fig1_regime_map.pdf` (+ `_A.csv`, `_B.csv`) | C4 regime map, break-even s* | `ratios.parquet`, `claims/c4_breakeven.csv` (d = 20, 80), `claims/c4_breakeven_d5_lowshare.csv` (d = 5) |
| `fig3_bias_sd.py` | `figures/fig3_bias_sd.pdf` | C2, C3 bias and SD against d and p | `cells.parquet` |
| `fig5_tiers.py` | `figures/fig5_tiers.pdf` | C4 tiers G, A, O against DM | `tierA_cells.csv`, `ratios.parquet` |
| `fig6_cluster.py` | `figures/fig6_cluster.pdf` | C5 cluster designs | `cells.parquet` |
| `fig7_diagnostic.py` | `figures/fig7_diagnostic.pdf` | C6 diagnostic, per-group gains | `diagnostic.csv`, `diag_cells.parquet`, `diagnostic_groups.csv`, `acceptance.csv` |
| `fig9_coverage.py` | `figures/fig9_coverage.pdf` | C8 coverage against bias/SD and L | `cells.parquet` |
| `figA2_variance.py` | `figures/figA2_variance.pdf` (+ `_A.csv`, `_B.csv`) | C1 variance = sigma^2 L / n, exponents | `cells.parquet`, `claims/c1_exponents.csv` |
| `figA4_p.py` | `figures/figA4_p.pdf` | C3 p-dependence at every degree | `claims/c3_p_dependence.csv` |
| `figA8_robust.py` | `figures/figA8_robust.pdf` (+ `_A.csv`, `_B.csv`) | C7 edge noise, real against synthetic | `claims/c7_edge_noise.csv`, `claims/c7_real_vs_synthetic.csv` |
| `t1_mechanisms.py` | `tables/t1_mechanisms.tex`, `tables/t1_calibration_full.tex` | C0 mechanisms and calibration | `calibration.csv` |
| `t2_acceptance.py` | `tables/t2_acceptance.tex` | C6 acceptance-rule criteria | `acceptance.csv`, `claims/c6_verdict.csv`, `bias_reference.csv` |
| `t3_regime.py` | `tables/t3_regime.tex` | C4, C8 regime shares and coverage by factor | `claims/c4_regime_share.csv`; coverage column from `cells` (the Fig 9 population) |
| `t4_p6_coverage.py` | `tables/t4_p6_coverage.tex` | C10 (P6) coverage of the sensitivity interval at the frozen kappa-hat, HC0 and equal-width controls, by mechanism | `p6/p6_confirmatory_curve_by_mechanism.csv`, `p6/p6_confirmatory_passrule.csv`, `p6/p6_frozen.json` |
| `t5_p6_curvature.py` | `tables/t5_p6_curvature.tex` | C10 (P6) estimated against true curvature | `p6/p6_confirmatory_mhat_diagnostics.csv` |
| `t6_snipe.py` | `tables/t6_snipe.tex` | C12 SNIPE(1), SNIPE(2) against the Chin regression: RMSE ratio, SD ratio, wins, bias, who wins in the cells where SNIPE wins | `snipe/sn_ratio.csv`, `snipe/sn_sd.csv`, `snipe/sn_wins.csv`, `snipe/sn_unbiased.csv`, `snipe/sn_wins_vs_comparators.csv` |
| `t7_crossover.py` | `tables/t7_crossover.tex` | C13 corner-cell crossover rule against the measured winner and two references | `snipe/sn_crossover.csv` |

Captions, placement and what each carries: `figures/CAPTIONS.md`. Each figure was run on the results of analysis commit `8286b26b587f` (regenerated on it; every CSV and table unchanged from the previous run, the P6 tables new) (`results/*.meta.json`), master seed 20261125.

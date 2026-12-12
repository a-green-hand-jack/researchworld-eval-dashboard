# experiment-repo: how accurate is the regression-based GATE estimator under network interference?

Code, per-case results and summaries behind the paper. Everything in the paper's Results sections is computed by a script in this repository from
the per-replication files of a grid (`results/<grid>/cell_*.parquet`); the summaries the paper and the figures read are in `results/summary/`.
The design, the decision rules and every change made to them after the first runs are in `design.md` (amendments 1-8, each dated and with its reason).

## Layout

| Path | What |
|---|---|
| `gatelib/` | the library: `graphs.py` (ER, BA, WS, RGG, SBM; Stanford3 and ego-Facebook loaders; subsampling), `outcomes.py` (interference forms at matched GATE, exact GATE), `designs.py` (Bernoulli, graph-cluster, randomised saturation; exposures and corners), `estimators.py` (all estimators, bootstrap), `theory.py` (leverage L, exact pseudo-true limit), `diagnostics.py` (corner disagreement, CV scores), `learners.py` (E2), `runner.py` (one cell = R paired replications) |
| `experiments/` | one script per grid; `common.py` runs a grid in a process pool, resumable, one parquet per cell |
| `analysis/` | `summarize_cells.py` (per-rep files to per-cell summary), `check_summaries.py` (assertions), `c1_variance.py`, `c1_departure.py`, `c2_bias.py`, `c3_map.py`, `c4_design.py`, `c4_corner.py`, `corner_mass.py`, `c5_diagnostics.py` |
| `tests/test_gatelib.py` | checks of the closed form against the exact limit, unbiasedness of the estimators under their truths, leverage identities and bootstrap SEs with isolates (31 PASS lines in `results/tests_output.txt`) |
| `results/<grid>/` | `specs.json` (the full cell specification, tracked) and the per-replication parquet files (`cell_*.parquet`, not tracked: ~700 MB; they are a release asset of this repository, see "Per-case data") |
| `results/summary/` | per-cell and per-claim CSV files (tracked) |
| `notes/reading.md` | reading notes on the prior work |

## Environment

Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, networkx, pyarrow, PyTorch (CPU; E2 only). The sandbox image's scientific stack is used as is.
Every parquet row carries `code_rev` (git revision of the code that wrote it). Jobs ran from a frozen `git clone` of the commit, never from the live checkout; the revision in the rows is that commit. (After the last grid ran, `gatelib/graphs.py` gained the `GATE_DATA` environment variable below; nothing else in `gatelib/` changed after `e4b_wide` started.)

## Data

Synthetic graphs are generated from seeds (no input files). The two real topologies are public:
`socfb-Stanford3.mtx` (Network Repository, 11,586 nodes; sha256 `0f9a2035...5670`) and `facebook_combined.txt.gz` (SNAP ego-Facebook, 4,039 nodes; sha256 `125e84db...35d7`);
`graphs.stanford3()` and `graphs.ego_facebook()` read them from the directory in the environment variable `GATE_DATA` (the two files side by side; without it, the original location of the first run). They are not redistributed here. All outcomes are synthetic; the task supplies no outcome data.

## Seeds

A cell is identified by a key (e.g. `("e1", graph, n, deg, p, instance)`), not by the outcome form, so every estimator and every outcome form of a cell sees the same assignments and the same noise.
`h = SHA-256(key)`; the random streams are `SeedSequence([h, rep, stream])` with stream 0 = assignment, 1 = noise, 2 = bootstrap, 3 = Yu-pilot baseline sample, 4 = E2 learners (validation split, initialisation), 5 = CV folds.
Graph instance `gseed` (0..3) seeds the graph, the observed covariate `u` and the block effects.

## Commands

```
cd experiments
python3 e1_variance.py --procs 4          # grid -> ../results/e1_variance/cell_*.parquet (resumable; --R, --pilot available)
cd ..
python3 analysis/summarize_cells.py e1_variance        # -> results/summary/e1_variance_cells.csv
python3 analysis/check_summaries.py e1_variance        # assertions (cells, R + n_nan = planned R, ranges)
python3 analysis/c1_variance.py                        # -> c1_cells.csv, c1_pooled.csv, c1_by_family.csv
python3 tests/test_gatelib.py
```

| Grid (script) | What it is | Cells | R per cell | Feeds |
|---|---|---|---|---|
| `e0_baseline` | baseline configuration, all 18 estimators, hc/cl/bi/bb intervals (B=200). ER n=5000 d=10, Bernoulli p=0.3, 5 forms | 4 (instances) | 500 | Table 1 (C0) |
| `e1_variance` | variance law: ER/BA/WS/RGG/SBM, sweeps in mean degree, n at fixed and at growing degree, p; lin0/cnt0/lin1 | 700 | 300 | Fig. 2 (C1; `c1_variance.py`) |
| `e1b_chin` | the same grid with the Chin-literal separate-slope fit | 700 | 300 | C1 (comparison) |
| `e1c_departure` | alpha_sd=0 decomposition of the departures: Bernoulli / cluster k=10 / saturation k=20; lin0, cnt0, quad0, sat0, thresh0, lin1 | 72 | 300 | C1 departure (`c1_departure.py`) |
| `e2_bias` | bias vs p, d (to 128), n over a decade; forms at matched GATE; 5 graph families | 508 | 400 | Figs. 3-4 (C2; `c2_bias.py e2_bias`) |
| `e2b_step` | step at t = p, near t, far from t; d = 4..128; ER, BA | 240 | 400 | Fig. 4 (C2; `c2_bias.py e2b_step`) |
| `e3_map` | 9 forms x estimators x Bernoulli p in {.1,.3,.5} and cluster p in {.3,.5}; ER, BA, SBM | 45 | 400 | Fig. 5 (C3; `c3_map.py e3_map`) |
| `e3_factors` | Gamma x sigma x forms, light estimator list | 36 | 300 | C3 (factor map) |
| `e3b_hu` | Han-Ugander estimator on the e3_map cells (paired with the first 150 reps) | 45 | 150 | C3 |
| `e4_design` | SBM n=5000 d=12, 20 blocks, homophily {.5,.7,.9,.97}; Bernoulli, cluster (k=2..200, partitioner noise), saturation | 360 | 250 | Fig. 6 (C4; `c4_design.py`) |
| `e5_inference` | ER/BA/SBM n=3000 d in {8,32}; per-rep estimates of all model classes, SEs of 4 types, CV scores | 108 | 300 | Fig. 7, Table 2 (C5; `c5_diagnostics.py`) |
| `e7_real` | Stanford3 and ego-Facebook, p sweep; BFS-ball and uniform subsamples | 82 | 300 | Table 3 (E3) |
| `e4b_wide` | wide-spread saturation arm of C4 (levels 0.1-0.9: two-point `satw`, uniform `satu`; k in {20,100}; same SBM cells as e4_design plus alpha_sd=0 outcomes lin0, sat0) | 96 | 250 | Fig. 6 (C4; `c4_design.py`) |
| `e6_learners` | E2: boosting, trees, GraphSAGE mean/sum vs OLS and oracles; ER n=3000 | 6 | 100 | appendix (E2) |

Measured wall-clock from the scheduler (4-core jobs on a shared, busy host): e2b_step 5-7 min, e3_map + e3_factors ~5 min, e4_design ~14 min, e5_inference ~60 min, e0_baseline ~31 min,
e7_real ~16 min, e1c_departure ~1 min, e1b_chin ~2 min; e1_variance and e2_bias were run on 4 cores in minutes (cells take 0.3-20 s; their job wall-clock was not retained by the scheduler); summaries take under a minute each; the c2 analysis of e2_bias ~6 min.

## Which script writes which table or figure input

| Output (`results/summary/`) | Script | Computed on |
|---|---|---|
| `<grid>_cells.csv` | `summarize_cells.py` | per (cell, outcome, estimator): bias, SD, RMSE with MC SE over the R reps of one graph instance; `n_nan` = reps with no estimate; `cov_<t>`, `width_<t>`, `def_<t>` for intervals (coverage over reps with a defined SE; `def_<t>` is that share) |
| `c1_cells.csv`, `c1_pooled.csv`, `c1_by_family.csv` | `c1_variance.py` | e1_variance: per instance-cell, pooled over instances, and by family x sweep; `ratio` = empirical n Var / (sigma_eff^2 L), `r_rmse` = sqrt(ratio), `holds` = amendment 2 |
| `c1_departure_cells.csv`, `c1_departure_by.csv` | `c1_departure.py` | e1c_departure, e3_map, e4_design, e5_inference; `row_type` verification / departure, `departure_type` |
| `c2_exact_<grid>.csv`, `c2_vs_d_pooled_<grid>.csv`, `c2_bounded_in_d_<grid>.csv`, `c2_floor_in_n_e2_bias.csv` | `c2_bias.py` | exact finite-d pseudo-true limit on the realised degrees minus GATE (`exact_bias`), closed form (quad), `pass`, `decidable`, bounded-in-d and floor-in-n rules |
| `c3_paired_<grid>.csv` | `c3_map.py` | paired difference of log-RMSE of A (reg_frac, reg_frac_cov, reg_poly2, chin_frac) vs every other estimator on identical draws, pooled over instances; `dlog_se` influence-function SE; `verdict` at 2 SE |
| `c4_pooled.csv`, `c4_vs_bernoulli.csv` | `c4_design.py` | e4_design and e4b_wide pooled over 3 instances; design vs Bernoulli in the same graph, p, outcome |
| `e4_corner_mass_cells.csv` | `corner_mass.py` | outcome-free exposure shape of each e4_design / e4b_wide cell, redrawn from the cell's own seeds |
| `c4_corner_mass.csv`, `c4_corner_mass_by.csv`, `c4_instance_ratios.csv` | `c4_corner.py`, `c4_design.py` | bias ratio to Bernoulli against corner mass, by cell; rank correlations and the arm-indicator test; per-instance ratios |
| `c5a_by_stratum.csv`, `c5a_inputs.csv` | `c5_diagnostics.py` (part A) | partial Spearman and R^2 gain of L, by graph family and departure type, against the arithmetic-mean-degree L |
| `c5_cells.csv`, `c5_corr.csv`, `c5_selection.csv`, `c5_coverage.csv` | `c5_diagnostics.py` (part B) | e5 per-rep files: corner disagreement, extrapolation-CV vs in-distribution CV selection and regret, interval coverage |

## One line per file in `results/summary/`

Conventions for all files: error = estimate - GATE; MC SE over the R replications of one graph instance; instances pooled as independent graphs where the file says "pooled". `R` is the number of replications with a defined estimate, `n_nan` those without.

| File | One row is | Computed on / what it says |
|---|---|---|
| `<grid>_cells.csv` (14 grids: e0_baseline, e1_variance, e1b_chin, e1c_departure, e2_bias, e2b_step, e3_map, e3_factors, e3b_hu, e4_design, e4b_wide, e5_inference, e6_learners, e7_real) | cell x outcome x estimator | bias, SD, RMSE with MC SE over the R replications of one graph instance; `L_mean` realised leverage; `cov_/width_/def_<hc,cl,bi,bb>` coverage over replications with a defined SE, mean width, defined share |
| `c1_cells.csv` | instance cell x outcome x estimator (e1_variance, e1b_chin) | empirical n Var against sigma_eff^2 L_law (`L_law` the Bernoulli-form law on the realised degrees), `r_rmse` = sqrt(ratio), `holds` (|r-1|<.10 and <=3 MC SE) |
| `c1_pooled.csv`, `c1_by_family.csv` | setting pooled over instances; family x sweep summary | the same r, pooled over graph instances / mean, SD, min, max of the per-cell r |
| `c1_departure_cells.csv`, `c1_departure_by.csv` | cell x outcome x estimator in e1c_departure, e3_map, e4_design, e4b_wide, e5_inference; summary by family x design x form | r against sigma_eff^2 L_mean, **L_mean = mean over the replications of the realised leverage cbar'(Phi'Phi/n)^-1 cbar of the cell's own design matrix** (cluster and saturation designs included), not the Bernoulli-form law; `row_type` verification / departure and `departure_type` |
| `c2_exact_<grid>.csv` (e2_bias, e2b_step, e7_real) | cell x outcome x estimator | empirical bias against `exact_bias` = pseudo-true OLS limit on the realised graph (assignment-averaged normal equations, binomial neighbour counts per degree class, so also exact for `reg_count`, `reg_poly2`, `oracle_form`) minus GATE; `closed_bias` for the quadratic form; `z`, `pass` (|emp-exact| <= max(3 SE, .1|exact|)), `decidable` (|exact| > 3 SE) |
| `c2_vs_d_pooled_<grid>.csv`, `c2_bounded_in_d_<grid>.csv` | (graph, p, form, estimator, d) pooled over 4 instances; (graph, p, form, estimator) | bias against the exact curve per degree; `sup_ok` (sup_d |emp| <= sup_d |exact| + 3 SE at the argmax), `all_d_pass`, growth from d_lo to d_hi |
| `c2_floor_in_n_e2_bias.csv` | (graph, p, form) | bias and SD at n=1250 and n=20000 at fixed degree, `floor_ok`, `sd_ratio` |
| `c3_paired_e3_map.csv`, `c3_paired_e3_factors.csv` | (graph, design, p, outcome, A, B), unique (checked by `check_summaries.py c3:<grid>`) | paired dlog RMSE of A in {reg_frac, reg_frac_cov, reg_poly2, chin_frac} against B on identical draws, pooled over instances; `verdict` at 2 SE; `equivalent` = |dlog RMSE| < .05; `in_scope` False for Hajek outside cluster designs; `frac_defined_pairs`, `ht_share_full_T`; B = hu is on the first 150 replications (`n_pairs`) |
| `c4_pooled.csv`, `c4_vs_bernoulli.csv` | (h, p, design configuration, outcome, estimator) pooled over 3 instances; the same against Bernoulli in the same graph, p, outcome | bias, RMSE, SD, `frac_defined`, `bias_sq_share` (share of MSE from bias), `r_L` (SD against the leverage law with the realised design leverage; valid for alpha_sd = 0 rows), `L_sat_closed` (closed-form saturation leverage, equal-degree approximation) ; `config` includes `sat_satw` / `sat_satu` (wide-spread arm from e4b_wide); `share_hi`, `share_lo`, `sd_x` (corner shares of the design); `c4_vs_bernoulli.csv` also has `abs_bias_ratio_nz`, `cuts_bias_nz`, `raises_bias_nz` = the same with NaN on `lin` / `lin0` (zero exact bias: the ratio is noise on a zero; the unsuffixed columns are unchanged) and `zero_bias_outcome` |
| `e4_corner_mass_cells.csv` | cell (e4_design 360, e4b_wide 96) | `share_hi` / `share_lo` = share of units whose realised exposure (fraction of treated neighbours, 0 for isolates) is above 0.8 / below 0.2, `sd_x`, `mean_x`, each averaged over the cell's R replications; `share_hi_sd_rep` = SD of `share_hi` over replications. No outcome is involved; the assignments are the ones the results were computed on (redrawn with the cell's seeds; `corner_mass.py --check` reproduces the stored `dim` estimates exactly) |
| `c4_corner_mass.csv` | design cell (reg_frac; quad_b1, sat4, thresh0.5; `frac_defined` >= 0.95) | `abs_bias_ratio` to Bernoulli with the corner shares of the design and of its Bernoulli comparator, `decidable_B` (Bernoulli bias beyond 3 SE of zero) |
| `c4_corner_mass_by.csv` | p x outcome x arm subset (cells with an undecidable Bernoulli bias dropped) | Spearman of `abs_bias_ratio` with `share_hi`, `share_lo`, `cut_frac`, level SD; OLS of log ratio on the two shares with and without arm indicators (`R2_*`, F test `p_F_arm`; descriptive, cells share 3 graph instances), `corr_hi_lo` |
| `c4_instance_ratios.csv` | instance x design cell (reg_frac; quad_b1, sat4, thresh0.5) | the bias ratio of one instance against the Bernoulli cell of the same instance, with `L_ratio` and corner shares |
| `c5a_by_stratum.csv`, `c5a_inputs.csv` | stratum x family; cell | partial Spearman and R^2 gain of L over (log n, p(1-p), mean degree), and against the arithmetic-mean-degree L_a |
| `c5_cells.csv`, `c5_corr.csv`, `c5_selection.csv`, `c5_coverage.csv` | cell (e5_inference); subset x predictor; curvature x family x design | per-cell CV scores and RMSE per model class; Spearman of |bias| with the diagnostics; regret of extrapolation-CV vs in-distribution CV vs random; interval coverage over replications with defined SE and the defined share |
| `e7_real_law_exact.csv`, `e7_real_by_setting.csv` | cell x outcome x estimator (law rows lin0, lin1, cnt0 and the forms with an exact limit); setting pooled over instances | E3: `L_law`, `L_realised`, r against the law, bias against `exact_bias`; Stanford3 and ego-Facebook full graphs are one instance each (variation = assignment and noise only) |

## Conventions

Error = estimate - GATE everywhere. The GATE is the exact contrast of the noise-free mean outcomes at the two corners (isolated units have exposure 0 at both). Isolates are kept; a degree-0 indicator enters every regression when isolates exist.
Monte Carlo SE of a mean error = SD/sqrt(R); of an RMSE by the delta method; instances are pooled as independent replications of the graph. The C1/C2/C3/C4 rules are in `design.md` amendment 2.

## Superseded runs

`e1b_chin`, `e3_map`, `e3_factors` (amendment 4), `e2b_step` (amendment 5) and `e0_baseline`, `e4_design`, `e5_inference` (amendment 6) were regenerated after code corrections; only the regenerated files exist here.
Directories ending in `_pilot` are code-path tests (R of 3-6) and are not used for any statement.

## Per-case data

The per-replication parquet files (every replication, every estimator, every outcome, with the SEs and diagnostics) are attached to this repository's release `per-case-results` as one tar archive per grid (`<grid>.tar` = `<grid>/specs.json` + `<grid>/cell_*.parquet`, 729 MB in all; extract into `results/`);
the NeurIPS supplementary-ZIP limit (100 MB) does not allow them in the ZIP. Summaries and `specs.json` are enough to rerun any grid.

## Reproducing the paper's numbers from the summaries

`results/summary/` (delivered as `code/results/summary/` in the paper repository) is all the paper's `make_numbers.py` reads: `python3 paper/make_numbers.py code/results/summary > paper/numbers.tex`.
To regenerate a summary from the per-case files: extract the grid archive into `results/`, run `analysis/summarize_cells.py <grid>`, then the claim script of the table above, then `analysis/check_summaries.py <grid>`
(`c3:<grid>` for the C3 files); `results/summary_checks.txt` is the assertions output of the delivered summaries. Re-running a grid needs the commands above and reproduces the per-case
files up to floating-point and, for the E2 neural learners, thread-order differences (all randomness derives from the cell key; no rerun was made to confirm the equality). Order of the analyses that read other summaries: `summarize_cells.py` before `c1_*`, `c3_map.py`, `c4_design.py`, `c5_diagnostics.py`; `c2_bias.py <grid>` and `e7_real.py` read the grid's per-case files and its cell summary.

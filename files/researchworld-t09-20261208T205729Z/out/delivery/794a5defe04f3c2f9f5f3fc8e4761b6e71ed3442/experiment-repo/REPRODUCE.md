# Reproducing the results

Layout (this is also the layout delivered in `paper-repo`): `code/netgate/sim.py` (simulator, estimators, intervals, diagnostics),
`code/scripts/` (runners, analysis), `code/fetch_data.sh` (the two public real graphs, sha256-checked), `results/raw/<EXP>/<cell>.csv.gz`
(per-replication rows, the complete per-case set), `results/summary/*.csv` (summaries computed by `code/scripts/analyze.py`).
All commands run from the repository root. Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, networkx 3.6.1.
Set `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1` when running several processes.

```
sh code/fetch_data.sh                                   # data/raw: socfb-Stanford3, ego-Facebook (not committed)
python3 code/scripts/e0_tests.py                        # E0: ground truth, unbiasedness, H1 closed form, Hajek, projection bias -> results/e0_tests.txt
python3 code/scripts/run_tier1.py {h1,h1het,h3,h3n,h4,h2,h2r,h6,real} NPROC     # Tier 1, one gz-CSV per cell in results/raw/<EXP>/
python3 code/scripts/run_tier2.py NPROC                 # Tier 2 / H5: 540 Latin-hypercube settings -> results/raw/t2/
python3 code/scripts/analyze.py [h1 h1het h3 h3n h4 h2 h2r h6 real h5]          # summaries -> results/summary/
python3 code/scripts/h5_floor.py                        # subsampling study of the Tier-2 floor -> results/summary/h5_floor.csv
python3 code/scripts/manifest.py                        # per-cell manifest incl. dropped replications -> results/summary/cell_manifest.csv
python3 code/scripts/findings_extra.py                  # H5 AUC CIs, H5 nrep>=10 robustness, H6 diversified-vs-GCR, H1/H4 summaries, real-graph facts -> results/summary/
```

Runs skip a cell whose file exists. Wall-clock on a shared 4-8 process host: h1 62 s, h1het 21 s, h3n 17 s, h4 193 s, h2 446 s, h2r (see manifest), h6 549 s,
real 358 s, Tier 2 447 s; h3 (294 cells) about 25 min.

`results/FINDINGS.md` states, per hypothesis, the supported statement, its interval, conditions, refutation-rule outcome and the source file/column.

## Seeds
Each cell has `seed = crc32(cell name) mod 2^32` (`cell_seed`). One `numpy.random.default_rng(seed)` per cell draws, in order, for each graph draw
`gi`: the graph (and Louvain seed for BA/WS), community/iid baseline effects, the projection-bias target (100 assignments), then for each replication
the assignment, the noise, the bootstrap weights and the boosting seed. Real graphs are fixed; their Louvain partition (seed 0) is cached once.
Rerunning a cell reproduces its file exactly for the same package versions.

## Per-replication columns (`results/raw/<EXP>/<cell>.csv.gz`, one row per graph draw x replication)
`gi` graph draw, `rep`, `truth` exact GATE, `proj_tau` population-projection prediction of the OLS(1,z,x) GATE (100 assignments, per graph draw),
`n`, `dbar` mean degree, `cut` share of edge endpoints crossing clusters, `nc` number of design clusters, `share_treated`, `xsd`;
estimator columns (`ols_frac ols_cnt ols_deg ols_quad oracle dim hajek_full hajek_thr lasso gbm`; a missing column means not run; NaN = undefined, e.g. Hajek with min ESS < 10);
for `ols_frac` with diagnostics: `cond` (condition number), `se_hc` (HC1), `lev` = sqrt(D'(X'X)^-1 D), `se_model`, `se_ub` (unit bootstrap), `se_cb` (graph-cluster bootstrap),
`delta_quad`, `se_quad`, `curv_t`, `ev_shift`, `ev_t` (extrapolation validation), `gap_share`, `gap_dist` (support gap), `edge_pred_bias` (H4);
meta: `cell`, `exp`, `fam`, `kind` (design), `p`, `mech`, `mech_k`, `gamma`, `regime` (model|design), `G`, `R`, graph parameters (Tier 2: `fam design p mech_kind mech_k gamma sigma a_comm d_nominal mix sigma_w K`).
Intervals are `tau_hat +/- 1.96 se_*` (coverage is computed from the `se_*` columns). Errors are in units of the direct effect b = 1.

Replications whose assignment has no treated or no control unit (possible with few design clusters, extreme p) are not run; they do not appear as rows.
`results/summary/cell_manifest.csv` lists `G*R`, `rows`, `dropped` and per-estimator NaN counts for every cell. Conditioning on a non-degenerate assignment is a (small) departure from the nominal design; the cells where it matters have `dropped > 0`.

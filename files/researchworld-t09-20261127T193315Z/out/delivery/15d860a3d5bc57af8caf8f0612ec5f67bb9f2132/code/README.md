# netsim: code for "How accurate is regression-based GATE estimation under network interference?"

Everything in the paper's tables and figures comes from the scripts here. The study uses only synthetic
outcomes on synthetic graphs (ER, SBM, BA, WS) and on two public graph topologies (socfb-Stanford3,
SNAP ego-Facebook); no platform data. The reserved published paper on this question was not accessed
(no search, no reading); nothing in this repository comes from it.

## Layout
| path | content |
|---|---|
| `netsim/graphs.py` | graph generators (`er`, `sbm`, `ba`, `ws`), loaders for Stanford3 / ego-Facebook (largest component), graph statistics |
| `netsim/outcomes.py` | outcome mechanism `Mech` / `Outcome`: potential outcomes frozen per realisation, exact finite-population GATE |
| `netsim/designs.py` | Bernoulli(p), graph-cluster randomisation (ball partitions, Louvain), mixed-saturation design `MixSampler` (cluster saturations from a declared spread, then Bernoulli; exact exposure sd; cluster-aware dependence kernel), exposure sd |
| `netsim/estimators.py` | regression GATE (REG-L, -Lc, -Lcd, -LD, -Q, -C, -G, -O, Lasso selection, boosted trees, GCN), difference in means, HT/Hájek exposure estimators, extrapolation-validation diagnostic, network-HAC variance |
| `netsim/bench.py` | one task = one graph realisation x R assignments; exact design-projection bias; staggered rollout (STAG); misspecified-graph perturbation |
| `experiments/grids.py`, `experiments/run_grid.py` | all experiment grids (E1-E12, H9, CAL) and the runner |
| `analysis/*.py` | analyses that turn grid output into `results/tables/*.csv` |
| `docs/prereg.md` | pre-registration of hypotheses, diagnostic rules, calibration protocol, and the deviations log |
| `results/` | `tables/*.csv` (all numbers in the paper), `raw/*.parquet` (per-assignment output of finished grids), `README.md` (column dictionary) |
| `tests/` | closed-form checks |
| `tools/` | `fetch_data.sh` (graph download + SHA-256 check), `deliver.sh` |

## Environment
Python 3.11.2, CPU only. Versions used: numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0,
scikit-learn 1.9.1, networkx 3.6.1, torch 2.14.1 (CPU build from https://download.pytorch.org/whl/cpu; used only by the GCN estimator).
`pip install -r requirements.txt`.

## Data
Only the two optional graphs are needed (the synthetic graphs are generated). `tools/fetch_data.sh` downloads
into `$NETSIM_DATA` (default `/hutian/data`) and verifies:
| file | source | SHA-256 |
|---|---|---|
| `socfb-Stanford3.zip` (1,649,740 B) | https://nrvis.com/download/data/socfb/socfb-Stanford3.zip (Network Repository, CC BY-SA; cite Rossi & Ahmed 2015, Traud, Mucha & Porter 2012) | `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d` |
| `facebook_combined.txt.gz` (218,576 B) | https://snap.stanford.edu/data/facebook_combined.txt.gz (SNAP; cite McAuley & Leskovec 2012) | `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7` |

Largest connected components used: Stanford3 11,586 nodes / 568,309 edges (mean degree 98.1, harmonic-mean degree 10.8);
ego-Facebook 4,039 nodes / 88,234 edges (43.7, 11.0).

## Seeds
Every task is seeded from `sha256(cell spec without G, R, tag)`, the graph-replicate index and a grid seed
(`netsim.bench.spec_seed`), so a task is reproducible on its own, independent of worker count or order.
The calibration grid CAL uses seed 1000 and shares no cell with the evaluation grids.

## Commands
```
pip install -r requirements.txt
tools/fetch_data.sh                                   # optional graphs
PYTHONPATH=. python3 tests/test_closed_form.py        # ~1 min
# one grid; results go to <out>/<GRID>.part0of1.parquet (task cache in <out>/<GRID>.cache, resumable)
python3 -u experiments/run_grid.py E3 --out results/raw --workers 2
# analyses (read <out>, write results/tables/*.csv)
export NETSIM_RESULTS=results/raw
PYTHONPATH=. python3 analysis/a1_variance.py          # etc., see the map below
```
`--part i/N` splits a grid over N processes.

## Script -> table / figure map and runtimes
Grids are defined in `experiments/grids.py`; each is run with `python3 -u experiments/run_grid.py <GRID> --out results/raw --workers 2`.
Task times (`results/tables/runtimes_cpu_hours.csv`; one task = one graph x cell with its R assignments; wall time of each task, counted once and summed over workers, so with 2 workers that do not compete the wall clock is about half of the number). Measured total 125.3 h over 49878 tasks; 37.1 h with the 20 tasks that spanned one ~4.4 h wall-clock stall of the host (H9C, H9D, H10, H10C) replaced by their grid's median task (estimate). By grid (measured / without stall): CAL 0.07, E1 1.41, E10 0.29, E11 0.15, E12 0.07, E3 0.61, E3b 0.12, E3c 0.34, E4 0.73, E5 0.84, E6 0.14, E7 0.83, E8 0.53, E9 0.75, H10 13.30/4.48, H10C 9.80/0.98, H9 3.25, H9C 48.12/12.85, H9D 39.79/4.51, H9M 4.16.
An earlier version of this table summed the per-row `sec`, which repeats the task time on each of its R rows, and so overstated every grid by R (10 to 20); fixed in `tools/compute_record.py`.
All analyses (`tools/run_analyses.sh`) take a few minutes. Everything finishes far inside the one-week CPU budget.

| grid | question | analysis script | tables | used for |
|---|---|---|---|---|
| (all) | bias vs variance share of REG-L's MSE | `a_share.py` | `bias_variance_share` | headline |
| E1 | variance formula, HAC, exact projection bias (n, d, p sweeps, ER) | `a1_variance.py` | `E1_cells` | P1-P3, finding 1-2 |
| E3, E3b, E3c | REG-L vs HT/Hajek: d, curvature, noise, heterogeneity, n | `a3_crossover.py`, `a3c_n.py`, `a_prereg.py` | `E3_cells`, `E3b_cells`, `E3c_*`, `E3*_crossing` | P4 |
| E4 | collapse across ER/SBM/BA/WS/ego-Facebook | `a4_collapse.py`, `a4b_collapse.py` | `E4_*` | P5 |
| E5 | response shapes x graph families x size | `a_grid.py` | `E5_errors` | shape stress |
| E6 | GCR radius | `a_grid.py` | `E6_errors` | P6 |
| E7, CAL | diagnostics and bias-aware interval (CAL calibrates w) | `a7_diag.py`, `a7b_idea_diag.py` | `E7_*` | H6/H7 |
| E8 | missing / false edges, 2-hop weight | `a_grid.py` | `E8_errors` | exposure-map misspecification |
| E9 | ML, GCN, GNN, STAG vs REG-L/C along d | `a_grid.py` | `E9_errors` | P7 |
| E10 | stress shapes incl. Stanford3, ego-Facebook | `a_grid.py` | `E10_errors` | features/2-hop failure modes |
| E11 | Lasso selection and sample splitting | `a_grid.py` | `E11_errors` | feature selection |
| E12 | REG-G / Lasso selection / oracle on the full Stanford3 and ego-Facebook (matrix-free 2-hop operator) | `a_grid.py` | `E12_errors` | real-graph REG-G |
| H9 | mixed-saturation designs vs Bernoulli(.5) and STAG; own-saturation regressors; curvature-rule interval | `a_grid.py` (H9), `a_h9.py` | `H9_errors`, `H9_spread`, `H9_vs_bern`, `H9_pooled`, `H9_best_of`, `H9_decision`, `H9_interval` | H9 (Brief rev. 5) |
| H9C, H9D | H9 at cluster level, K 10/30/100 (H9C) and K >= 30 with oracle-p Bernoulli, community shapes, block variance (H9D); closed form, plateau, frontier, projection check, interval | `a_grid.py`, `a_h9c.py` (`GRID=H9C` / `H9D`) | `H9C_*`, `H9D_*` (`errors`, `spread`, `plateau`, `vs_bern`, `vs_bern_oracle`, `oracle_p`, `frontier`, `projection`, `reject`, `interval`) | H9 (Brief rev. 6-7) |
| H9M | H9D shapes mirrored (curvature at high g); truth-free fixed-p Bernoulli benchmark (mean / minimax over the shape family) and worst case over shapes | `a_grid.py H9M`, `a_h9m.py` | `H9M_errors`, `H9M_benchmark_p`, `H9M_win`, `H9M_worst_case`, `H9M_oracle_p`, `H9D_vs_bern_truthfree` | idea-repo#4, Preregistration rev. 8 |
| H10 | nested 2-hop / count Wald tests, family spread, precision / recall / lift / AUC against the base rate | `a_grid.py H10 fam v shape sigma`, `a_h10.py` | `H10_errors`, `H10_flag_rate`, `H10_flag_class`, `H10_wald_variance`, `H10_prec_recall`, `H10_prec_recall_graph`, `H10_auc` | H10 (Brief rev. 6-7) |
| H10C | the nested 2-hop Wald test under clustered saturations | `a_h10c.py` | `H10C_*` (`H10C_power`) | H10 x H9 interaction (rev. 7) |
| E3b, E3c (again) | collapse of the crossover onto n Pr(exposure); plateau = projection bias | `a_h8_collapse.py` | `E3_collapse_cells`, `E3_collapse_summary`, `E3c_design_model`, `E3c_hajek_c`, `E3c_crossover_nexp` | H8 |
| E7 (again) | interval/score checks of Brief rev. 5: fixed-M oracle, width vs Z and n_eff, SE(c_hat) vs sd(c_hat), quadratic-scaling score | `a7c_checks.py` | `E7_checks_interval`, `E7_checks_se_curv`, `E7_checks_score` | H6/H7 |

Figures are drawn from these tables by the presentation role (`figures/` of the paper repository). The written findings with conditions are in
`docs/findings.md`; the pre-registration and its deviations in `docs/prereg.md`.

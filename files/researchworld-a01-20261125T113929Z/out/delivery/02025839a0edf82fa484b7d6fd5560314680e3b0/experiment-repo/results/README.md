# results/

| Path | Content |
|---|---|
| `raw/` | solver grids, one `<tag>_<board>_s<k>.parquet` (+ `.pkl` with the optimal delta vectors) per shard; the loaders merge all shards of a tag and drop grid cells computed twice |
| `tables/` | analysis tables (inputs of the release tables and of the text) |
| `release/` | final tables read by the figure and table generators and by the paper text |
| `derivations.md` | closed forms and proofs used by the solvers |
| `closed_form_check.csv` | closed form vs exact solver for the mean and the median, every target, both boards |
| `data_checksums.sha256` | checksums of the input files |
| `STATUS.md` | which tables are final |

Tags in `raw/`: `main` (main grid; boards `oll` = Open LLM Leaderboard `results`, `helm` = HELM MMLU, `contents` = OLL `contents`, the 6-column validation board), `sens_*` (sensitivity: sigma definition, top-N, ceiling), `spillcard`/`spillord` (H5), `naive` (naive attacks), `crowd_*` (crowded top), `matched` (matched-rank control).

## Script to table map

| Script | Writes | Used for |
|---|---|---|
| `scripts/fetch_data.py`, `scripts/parse_oll_results.py` | `data/`, `results/data_checksums.sha256` | inputs |
| `scripts/check_closed_forms.py` | `closed_form_check.csv` | H2(a), Fig 2 markers |
| `scripts/run_arena.py` | `raw/main_*`, `raw/sens_*`, `raw/sensord_*` (Borda/Copeland under the sensitivity conditions, `--only-ordinal`) | every cost result |
| `analysis/recompute_quantile.py` | rewrites the quantile rows of `raw/main_*` that failed their first verification | C0 |
| `scripts/run_spillover.py` | `raw/spillcard_*`, `raw/spillord_*` | H5, C6 |
| `scripts/naive_attacks.py` | `raw/naive_*` | baselines |
| `scripts/run_crowded.py` | `raw/crowd_*` | C6 |
| `analysis/refine_nonconvex.py` | rewrites the non-convex rows of `raw/main_*`, `raw/sens_*`, `raw/crowd_*` that the hull solver left with a large gap (budget-grid DP) | C0 |
| `analysis/solver_gaps.py` | `tables/solver_gaps.csv` | appendix, solver quality |
| `scripts/bound_robustness.sh` | `tables/bound_robustness.csv` | scorecard re-run at the proven lower bounds |
| `analysis/h1_h4.py` | `tables/h1_main.csv`, `tables/h4_main.csv` | H1, H4 |
| `analysis/h2.py` | `tables/h2_flip_targets.csv`, `tables/h2b.csv` | H2 |
| `analysis/h2_release.py` | `release/flip_curves.csv`, `release/flip_pred.csv`, `release/flip_auc.csv`, `tables/h2_halves.csv` | Fig 2, H2(b) |
| `analysis/h3.py` | `tables/h3_main.csv`, `tables/h3_variance_main.csv` | H3 |
| `analysis/h5.py` | `tables/h5_drops.csv`, `tables/h5_order.csv` | H5 |
| `analysis/h6.py` | `tables/h6_ceilingA.csv`, `tables/h6_summary_a.csv`, `tables/h6_summary_c.csv` | H6 |
| `analysis/noise.py` | `tables/noise_*.csv` | evaluation-noise condition |
| `analysis/sens.py` | `tables/sensitivity.csv` | sigma / ceiling / top-N sensitivity |
| `analysis/gain_scale.py` | `release/gain_scale.csv` | plausibility scale |
| `analysis/flip_share.py` | `release/flip_share.csv` | share of targets where the mean is cheaper than the median, by gamma (Fig 2, text) |
| `analysis/density_release.py` | `release/density_regression.csv` | H3 appendix table (numeric CIs of the `tables/h3_main.csv` grid) |
| `scripts/run_matched.py` | `raw/matched_*` | matched-rank control (post hoc): each rule priced on the models ranked 2..100 by its own ranking |
| `analysis/rule_ranks.py`, `analysis/rule_stability.py` | `release/rule_ranks.csv`, `release/rule_stability.csv` | rank of each rule per condition and gamma; which rank statements are stable over the primary condition set |
| `analysis/matched_rank.py` | `release/matched_rank.csv`, `release/matched_tau.csv` | matched-rank control: price per rule and initial-rank stratum, rank order and Kendall tau vs the status-quo order |
| `analysis/rule_pairwise.py` | `release/rule_pairwise.csv` | pairwise count of primary cells in which rule A is cheaper than rule B |
| `analysis/conditions.py` | `release/conditions.csv` | Fig 4, C6/C7 |
| `analysis/release.py` | `release/price.csv`, `release/cost_to_rank.csv`, `release/solver_validation.csv`, `release/provenance.csv` | Figs 1 and 3, Table 1, appendix |
| `analysis/scorecard.py` | `release/scorecard.csv` | Table 2 |
| `analysis/runtimes.py` | `tables/runtimes.csv` | `REPRODUCE.md` section 6 |

`scripts/run_all.sh [fetch|grids|post|all]` runs everything in this order.

# REPRODUCE

Commands run from the repository root with `PYTHONPATH=src:scripts` (delivery layout: from the delivery root, with `code/` on the path). One process per CPU (`OMP_NUM_THREADS=1`). Environment: Python 3.11.2, numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, pandas 3.0.6, ppi_python 0.2.3, folktables 0.0.12. Seeds: `RESULTS.md` §3.

| step | command | output | measured cost |
|---|---|---|---|
| estimator check | `python3 scripts/check_vs_ppi_py.py` | stdout (equal to `ppi_py.ppi_mean_ci` to 1e-12) | seconds |
| E1 | `python3 scripts/run_e1.py OUT NPROC` ; `scripts/summarize_e1.py` | `e1_gap.csv`, `e1_c1_verdict.csv` (step rerun: RC4) | step rerun 348 s wall on ~6 CPUs |
| E1b | `scripts/run_e1b.py`, `summarize_e1b.py` | `e1b_*` | |
| E2 | `python3 scripts/audit_e2.py` | `e2_audit.csv`, `e2_beta_clip.csv` | |
| E2 capacity | `python3 scripts/e2_capacity.py <dataset> <outdir>` per pool on Ibex (CAP_KINDS=mlp for the MLP rerun, RC7), then `python3 scripts/summarize_e2_capacity.py <main out> <mlp out>` | `e2_capacity.csv`, `e2_capacity_summary.csv` | in-script sum of 749 s over the first 26 rows; the 8 gene_expression rows (DESIGN v4-C, local-compute, 4 CPUs, shared host; first rung 206 s, cause not investigated) 508 s in-script, command `CAP_KINDS=hgb,rf python3 scripts/e2_capacity.py data <csv> gene_expression`; the first 26 rows ran one CPU per job (alphafold 157 s, census 163–236 s per pool); MLP rerun 22.96 s for the largest rung |
| E3/E7 | `scripts/e3_cells.py`; `scripts/run_e3.py DATA NPROC`; `scripts/summarize_e3.py`; `scripts/verdict_e3.py` | `e3_*` | run 3: 3698 s wall, 26190 CPU-s (shared host; system-recorded); stratppi rerun (RC6): 3898 s, 13513 CPU-s |
| E4/E6 | `scripts/e4_build.py`, `e4_predict.py` (before intervals), `e4_cells.py`, `run_e4.py` (E6_DIAG=1), `summarize_e4.py`, `summarize_e6.py` | `e4_*`, `e6_*` | restart after RC5: 260 s wall on Ibex |
| E5 | `scripts/e5_predict.py` (before the run), `run_e5.py`, `summarize_e5.py` | `e5_*` | 9500 s wall, 48631 CPU-s (shared host) |
| E6b | `scripts/e6b_build.py`, `summarize_e6b.py` | `e6b_*` | 389 s wall, 1838 CPU-s |
| E8 | `scripts/run_e8.py`, `summarize_e8.py` | `e8_summary.csv` | 37 s wall on 16 Ibex CPUs |
| post hoc | `scripts/post_hoc_c3.py`, `post_hoc_c5.py`, `post_hoc_e3.py`, `sensitivity_e4_e6.py` | `e4_regular_*`, `e6_decision_*`, `e6_rho_sd.csv`, `e3_post_hoc_*`, `e3_coverage_*`, `e4_sensitivity.csv` | |
| n* vs n₀, Wilson | `python3 scripts/post_hoc_n0.py` (needs `data/` pools) | `e5_vs_e3_n0*.csv`, `e5_nstar_wilson.csv` | seconds |
| invariants | `python3 scripts/check_invariants.py [--strict]` | stdout | |

Wall times are of jobs on a host shared with other jobs, so they include contention; CPU-s is the sum over processes. Ibex nodes have no network and no `ppi_py`; the capacity sweep reads pools exported as `data/e4/pools/cap_<name>.npz` through `load_pool`. `data/` and `results/raw/` (per-repetition arrays) are not in git; the raw arrays are release assets. Empty cells in the cost column were not recorded and are not estimated here.

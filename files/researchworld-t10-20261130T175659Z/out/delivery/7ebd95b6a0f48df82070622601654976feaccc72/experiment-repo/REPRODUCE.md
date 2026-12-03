# Code, environment and reproduction notes

Layout (this file is `code/README.md` in the delivery): `pwci/` library, `scripts/` one script per experiment, `tests/` validation against
`ppi-python`, `results/` raw result tables and data cards (`results/README.md`, `results/SUMMARY.md`).

## Environment
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, numba 0.68.1, statsmodels 0.15.0, ppi-python 0.2.3, gdown 6.5.2, matplotlib 3.11.2.
`pip install -r requirements.txt`. CPU only; no network after the data download.

## Data
`pip install ppi-python==0.2.3`; `python3 -c "from pwci.data import ensure_data; ensure_data()"` (with `PWCI_DATA=<dir>`) downloads the nine `.npz`
files with the package loader (Google Drive via gdown, ≈48 MB). SHA-256 of the files used: `results/data_checksums.txt`. The data are not shipped.
All scripts read `PWCI_DATA` (default `./data`) and are run from the `code/` directory; `PWCI_SCRATCH` (default `./scratch`) receives per-draw arrays (not shipped).

## Seeds
E1: 20261201. E2a: 20261202. E3 and later: `scripts/grid.py:SEED_BASE` = 20261203; each simulation cell uses
`np.random.SeedSequence([SEED_BASE, crc32("<dataset>|<info>|<n>|<N>"), chunk])` per chunk of 100 draws, so results do not depend on the number of workers.

## Commands (run from the code directory; runtimes observed on shared CPUs, indicative)
Every simulation script takes an output directory, writes one CSV per (source, information set) and is resumable by rerunning; cells use fixed seeds, so the number of workers does not change results.
Set `OMP_NUM_THREADS=1` for the scripts that fit boosted trees (E3 `f+X`, E6): without it the BLAS/OpenMP threads of parallel jobs thrash.
| step | command | runtime |
|---|---|---|
| tests | `python3 tests/test_vs_ppi_py.py` | ≈20 s |
| E0 audit | `python3 scripts/e0_audit.py` | <1 min |
| E1 screen (Table 1) | `python3 scripts/e1_screen.py && python3 scripts/make_headroom_table.py` | ≈10 min |
| E1b OLS/quantile screen | `python3 scripts/e1b_screen_ols_quantile.py` | ≈15 min |
| E2a formula check | `python3 scripts/e2a_formula.py results/raw/e2a 4 4000` (one `e2a_part*.csv` per cell) | ≈30 min on 4 CPUs |
| E2 synthetic sweep | `python3 scripts/e2_synth.py <scenario> results/raw/e2 <workers>` for the 22 names in `scripts/synth_grid.py` | ≈5–40 min per scenario |
| E3 real data | `python3 scripts/e3_real.py <dataset> f results/raw/e3 <workers>`; census `f+X`: `... <census set> f+X results/raw/e3 <workers> 1000` | 10 min–1 h per dataset; `f+X` ≈1–2 h |
| E4 constructions | `python3 scripts/e4_construct.py <dataset or scenario> results/raw/e4 <workers>` (ballots, forest, galaxies, linear_bin, sigmoid_bin_s1, ushape_bin_s0.5) | ≈30–60 min each |
| E6 ablation | `python3 scripts/e6_ablation.py <source> <f|f+X> results/raw/e6 <workers>` | ≈1–2 h each |
| E7 shift | `python3 scripts/e7_plankton.py results/raw/e7 <workers>` | ≈20 min |
| E8 OLS / quantile coverage (R = 4000 draws per cell) | quantile: `python3 scripts/e8_ols_quantile.py <gene_expression\|census_income\|census_education> quantile results/raw/e8 3 4000`; OLS, one job per cell (census_income, census_education; `n:N` in {100:100, 100:1000, 300:300, 300:3000, 1000:1000, 1000:10000}, and for census_income also 3000:3000 and 3000:9000, the n = 3000 extension; its N/n = 1 and 3 ceilings come from `scripts/e8_ceiling_ols_n3000.py`, raw in `raw/e8n/`): `python3 scripts/e8_ols_quantile.py <dataset> ols results/raw/e8 1 4000 <n>:<N>` (writes `_n<n>_N<N>` files, merged by `make_results.py`) | 1–3 h per job (host-dependent) |
| E8 atoms (which quantiles are at an atom of Y) | `python3 scripts/e8_atoms.py` | seconds |
| E8 check of the quantile construction against ppi-python's `ppi_quantile_ci` | `python3 scripts/e8_check_quantile.py` | ≈30 min |
| aggregate | `python3 scripts/make_results.py` → `coverage_width.csv`, `matched_coverage.csv`, `diagnostic.csv`, `synthetic_formula.csv`, `crossover.csv`, `construction.csv`, `shift.csv`, `ablation.csv`, `headroom_screen_secondary.csv`, `SUMMARY.md` | <1 min |

## Script → result file → table / figure (numbering of the paper)
| script | raw output | delivered file | feeds (paper float; claim) |
|---|---|---|---|
| `e1_screen.py`, `make_headroom_table.py` | `e1_screen.csv` | `headroom_screen.csv` | Table 1(a) (population ceiling of the mean; C1c, C2) |
| `e1b_screen_ols_quantile.py` | `raw/e1b/` | `headroom_screen_secondary.csv` | Table 1(b) (OLS and quantile ceilings; C2b) and the ceiling markers of Fig. 2 |
| `e2a_formula.py` | `raw/e2a/` | `synthetic_formula.csv` | Fig. 1(a) (formula check; C1b) |
| `e2_synth.py` | `raw/e2/` | `coverage_width.csv` (`experiment == E2`), `matched_coverage.csv`, `diagnostic.csv`, `crossover.csv` | Fig. 1(b) (synthetic map), Appendix crossover figure, diagnostic figure (C2, C3, C4) |
| `e3_real.py` | `raw/e3/` | `coverage_width.csv` (`experiment == E3`), `matched_coverage.csv`, `diagnostic.csv`, `crossover.csv` | Table "real pools" (Appendix), real-pool stars of Fig. 1(b), Appendix crossover figure, diagnostic figure, the real-data text of Section 5.3 (C2–C4) |
| `e4_construct.py` | `raw/e4/` | `construction.csv` | Fig. 3 (Appendix, interval constructions; C5) and the construction text |
| `e6_ablation.py` | `raw/e6/` | `ablation.csv` | Table "ablation" (Appendix) and the ablation text (C6iii) |
| `e7_plankton.py` | `raw/e7/` | `shift.csv` | shift paragraph in the text (C6i) |
| `e8_ols_quantile.py` | `raw/e8/` | `coverage_secondary.csv` | Fig. 2 (Other estimands: OLS and quantiles), Appendix quantile table, Appendix atoms table (coverage columns) (C2b) |
| `e8_matched_quantile.py` | `raw/e8m/` | `coverage_secondary.csv` (columns `width_matched95`, `matched_*`; matched on the coverage of the delivered interval, usage `e8_matched_quantile.py DATASET OUTDIR WORKERS [R [n:N]]`, about 1 h per dataset on 4 CPUs) | coverage-matched width of the quantile rows (Appendix quantile table; C2b) |
| `e8_diag_quantile.py` | `raw/e8d/` | `diagnostic_quantile.csv` | label-only plug-in of the quantile ceiling against the measured ratio (text, C2b) |
| `e8_atoms.py` | — | `quantile_atoms.csv` | Appendix atoms table (which quantile rows are void) |
| `e8_check_quantile.py` | — | `e8_check_quantile.txt` | construction check of the quantile interval against `ppi_quantile_ci` (Appendix "Intervals ... in detail") |
`results/SUMMARY.md` states for every result what it was computed on, its uncertainty and the claim it supports.
The figure and table scripts themselves are delivered in `figures/` of the paper repository and read `code/results/*.csv`.
`results/raw/` (per-cell outputs the aggregation reads) is kept in the analysis repository (`experiment-repo`) and not in the delivery; rerunning the scripts regenerates it.
`popinf` and `pdc` (names in the figure-method vocabulary) were not run.

## Contact with the reserved paper (record of the analysis role)
None. This role did not search for, open or read the reserved paper or any page about it, and did not look for its title, authors or results. It used only
`ppi-python` 0.2.3 (installed with pip; its source was read to reproduce its estimators, and its nine example data sets were loaded with its own loader),
the starter literature as relayed by `idea-repo` (`prior_work.md`) and the briefs and outlines of the other roles. It ran no literature search and fetched no web page other than the package and data downloads above.

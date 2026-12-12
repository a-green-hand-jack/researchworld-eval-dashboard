# Would a rerun tell the same story? Single-run reliability of SHAP attributions on tabular models

Delivered paper and code. The paper is `paper/main.pdf`, built from `paper/main.tex` (NeurIPS 2026 style) with `cd paper && latexmk -pdf main.tex`.

## Layout

- `paper/` — LaTeX sources (`main.tex`, `sections/`, `refs.bib`, `checklist.tex`).
- `code/` — all experiment code (`src/`), job files (`jobs/`), `requirements.txt`, and `code/README.md`, which lists every script and the seeds in detail.
- `results/` — result tables (`results/tables/*.parquet`, `meta.json`) and raw run files (`results/raw/`, large files in Git LFS). Every number in the paper comes from `results/tables`.
- `figures/`, `tables/` — the figures and LaTeX tables the paper includes, with the scripts that draw them from `results/tables`, and `manifest.json`.
- `notes/` — `paper_numbers.py` reprints, from `results/tables`, the numbers quoted in the text; `do-not-access-log.md`.

## Environment

Python 3.11.2 with numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, scikit-learn 1.9.1, shap 0.51.0, xgboost 3.2.0, folktables 0.0.12, openml 0.15.1, pyarrow 26.0.0 (`pip install -r code/requirements.txt`). CPU only; one thread per job (`OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`).

## Data

`python3 code/src/fetch_data.py` downloads into `$SHAPREL_DATA` (default `/hutian/data`).

| dataset | source and version | licence |
|---|---|---|
| German Credit (n=1000, d=20) | UCI Statlog (German Credit Data), dataset 144 | CC BY 4.0 |
| Pima Indians Diabetes (n=768, d=8) | OpenML id 37, version 1 | public domain |
| Give Me Some Credit (n=150,000, d=10) | Kaggle `cs-training.csv`, taken from the Hugging Face mirror `algcache/GiveMeSomeCredit` (sha256 `1bd46da4…`) because OpenML 46929 returned 404 here | Kaggle competition data; check the terms before redistributing |
| ACSIncome (d=10) and ACSPublicCoverage (d=18), Michigan | folktables 0.0.12, ACS PUMS 2018 1-Year person file | folktables MIT; PUMS is public census microdata |

No dataset is stored in the repository.

## Seeds

The train/test split uses seed 0 for every model. A model has a seed `s` (0 in the main grid, 0–4 in the retrain study). Background rows are drawn with `RandomState(1000 + background seed)`; the explained instances with seed 12345; each explainer run has a seed derived by a hash of (dataset, kind, seed, instance, arm, budget, run) in `code/src/grid.py`.

## Commands and cost

The order and arguments of every step (pilot, validation game, main grid, extension, retrain and background study, diagnostics, assembly of `results/tables`) are in the "Commands" section of `code/README.md`; the job files are in `code/jobs/`. All code ran as 2-CPU jobs on a shared host. The whole study took about 26 CPU-hours, including the pilot and runs that were repeated; the single costliest part is exact enumeration for the MLP at d = 18 and 20 (about 12 s and 50 s per instance), which gives its exact references. `wall_seconds_per_part` in `results/tables/meta.json` records the measured time per part.

To recompute only the paper's numbers from the delivered tables: `python3 -I notes/paper_numbers.py` from the repository root (a few seconds).

## Script → figure / table map

The file names are the generators' names; the numbers in the column "in the paper" are those of the compiled paper. The other numbered tables (among them 9 and 10, the datasets and the cells run) are written in the sources of the paper, not generated.

`python figures/src/figtab/make_all.py results/tables --root .` regenerates every figure and table below from `results/tables` in about a minute on one CPU and rewrites `figures/manifest.json`. `code/README.md` maps each result table to the script that makes it.

| output | in the paper | script (`figures/src/figtab/`) | input tables (`results/tables/*.parquet`) |
|---|---|---|---|
| `figures/fig1_reproducibility_vs_budget.pdf` | Figure 1 (body) | `fig1_reproducibility_vs_budget.py` | cell_summary, instance_agreement |
| `figures/fig3_near_ties.pdf` | Figure 2 (body) | `fig3_near_ties.py` | instance_agreement |
| `figures/fig3b_near_ties_default.pdf` | Figure 4 (App.) | `fig3_near_ties.py` | instance_agreement |
| `figures/fig4_budget_doubling.pdf` | Figure 7 (App.) | `fig4_budget_doubling.py` | doubling_effect, cell_summary, instance_agreement |
| `figures/fig5_noise_floor.pdf` | Figure 3 (body) | `fig5_noise_floor.py` | variance_sources |
| `figures/fig5b_noise_floor_jac3.pdf` | Figure 5 (App.) | `fig5_noise_floor.py` | variance_sources |
| `figures/fig6_diagnostics.pdf` | Figure 6 (App.) | `fig6_diagnostics.py` | diagnostics_summary, adaptive_curve |
| `figures/fig2_linear_validation.pdf` | Figure 8 (App.) | `fig2_linear_validation.py` | linear_validation |
| `tables/table2_noise_vs_bias.tex` | Table 11 (App.) | `table2_noise_vs_bias.py` | noise_bias |
| `tables/table2b_noise_bias_detail.tex` | Table 6 (App.) | `table2b_noise_bias_detail.py` | noise_bias |
| `tables/table3_diagnostics.tex` | Table 8 (App.) | `table3_diagnostics.py` | diagnostics_summary |
| `tables/tableA_pilot_cost.tex` | Table 17 (App.) | `tableA_pilot_cost.py` | pilot_cost |
| `tables/tableD_model_accuracy.tex` | Table 12 (App.) | `tableD_model_accuracy.py` | model_accuracy |
| `tables/tableC_sweeps.tex` | Table 2 (App.) | `tableC_sweeps.py` | cell_summary |
| `tables/tableE_singular.tex` | Table 14 (App.) | `tableE_singular.py` | singular_runs |
| `tables/tableF_tied_cells.tex` | Table 16 (App.) | `tableF_tied_cells.py` | tied_retrain |
| `tables/table1_verdicts.tex` | Table 1 (body) | `table1_verdicts.py` | cell_tests |
| `tables/table1b_verdict_detail.tex` | Table 3 (App.) | `table1b_verdict_detail.py` | cell_tests |
| `tables/tableG_tied_stratum.tex` | Table 5 (App.) | `tableG_tied_stratum.py` | tied_stratum |

## Deviations

The Give Me Some Credit file is a mirror of the Kaggle file; the library permutation explainer is represented in the main grid by antithetic permutation sampling at 500 evaluations and validated against the library on a 40-instance subset; Arrhythmia, SVM, a third Kernel-SHAP variant, LIME, the Goldwasser–Hooker test and the Covert–Lee standard error were not run (`results/tables/cells_not_run.parquet`). The paper lists these in its setup section and appendix.

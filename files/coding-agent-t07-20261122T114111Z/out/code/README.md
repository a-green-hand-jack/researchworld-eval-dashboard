# Predicting full-benchmark LLM accuracy from a few items — code and paper

Paper: `paper/main.pdf` (LaTeX source `paper/main.tex`, NeurIPS 2026 template `paper/neurips_2026.sty`, checklist included).
Design document written before the main grid (and its post-pilot notes): `DESIGN.md`.

## Environment
* Linux, CPU only. **Only 4 cores are usable** (cgroup quota 400000/100000) although `nproc` reports 40; all run times below are for 4 processes.
* Python 3.11.2 in a venv (`python3 -m venv venv && venv/bin/pip install numpy scipy joblib scikit-learn pandas matplotlib pymupdf`), versions in `requirements.txt`
  (numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, pandas 3.1.1, matplotlib 3.11.2, joblib 1.6.0; pymupdf only for inspecting the PDF).
* LaTeX: `latexmk -pdf` (pdfTeX, TeX Live of the Debian image). Run Python with `-I` (isolated mode) as in `code/run_all.sh`.

## Data (version)
`sh code/get_data.sh` downloads the 13 `.jbl` score matrices and the model lists from
`https://github.com/socialfoundations/benchmark-prediction` at the fixed commit `55faff496947789f94e6b5908c77cbc3e84f81ad` (MIT licence; upstream: Open LLM Leaderboard, HELM) into `data_raw/`.
Nothing else is downloaded. The `benchpred` package of that repository is **not** used; all methods are re-implemented in `code/bp.py`.
Models with a response vector identical to an earlier model's are removed (193 of 3396 rows; per benchmark in `paper/tables/datasets.tex`).

## Seeds
Every random object is seeded from `np.random.SeedSequence([benchmark_id, scheme_id, split, n, replicate])` (see `code/bp.py::make_split`, `code/run_grid.py`).
IRT fits use seed `1000*benchmark_id + split`; k-means seed from `[benchmark_id, scheme_id, split, n, 99]`; bootstrap seeds 2024 (main), 7 (ablation/shift), 11 (contrasts). All regenerations (aggregation, tables, numbers) were verified to be byte-identical when re-run.

## Commands and measured wall-clock (4 processes)
`sh code/run_all.sh` runs everything in order (about 1.3 h in total). Individual measured times:

| step | command | time |
|---|---|---|
| tests | `python -I code/tests.py` | 33 s |
| dev tuning | `code/dev_tune.py`, `code/dev_tune2.py`, `code/dev_analyse.py` | ~3.3 min + 0.4 min |
| main grid (660 jobs) | `code/run_grid.py results/main 10 20 --procs 4` | 2098 s |
| aggregation | `code/aggregate.py results/main` | 37 s |
| ablations (1600 jobs) | `code/ablate.py` | ~12 min + ~3 min (two launches: first 1280 jobs, then 320 more) |
| shift sweep (390 jobs) | `code/shiftsweep.py` | ~15 min |
| variance floor | `code/floor_analysis.py` | ~5 min |
| ablation/shift aggregation | `code/aggregate_extra.py` | 6.9 min |
| contrasts | `code/contrast.py` | 1.1 min |
| tables, numbers, figures, appendix | `code/make_tables.py`, `make_numbers.py`, `make_figs.py`, `make_appendix.py`, `check_macros.py` | < 1 min |

Logs: `results/*.log`. Memory: below ~2 GB per process (not measured precisely).

## Map: paper item -> script -> inputs
| item | script | inputs |
|---|---|---|
| all in-text numbers (`\V{...}` macros) | `code/make_numbers.py` -> `paper/numbers.tex` | `results/main/summary.csv`, `split_level.csv`, `results/ablate_summary.csv`, `shift_summary.csv`, `contrasts.csv`, `floor.csv`, `dataset_counts.json`, `results/main.log`, `results/main/config.json` |
| Fig. 1 `figs/main.pdf`, Fig. 2 `figs/bias.pdf` | `code/make_figs.py` | `results/main/summary.csv` |
| Table 1 (`tables/main_n50.tex`), Tables 4-7 (`all_n_*.tex`, `drho_by_n.tex`), Table 8 (`rmse_tau_n50.tex`), Table 9 (`perbench_n50.tex`) | `code/make_tables.py` | `results/main/summary.csv`, `split_level.csv` |
| Table 2 / 13 (`shift_n100.tex`, `shift_n25.tex`) | `code/make_tables.py` | `results/shift_summary.csv` |
| Tables 10-12 (`abl_*.tex`) | `code/make_tables.py` | `results/ablate_summary.csv` |
| Table 3 (`datasets.tex`) | `code/make_tables.py` | raw `.jbl` files |
| App. A.2 known-answer tests (`tests_summary.tex`) | `code/make_appendix.py` | `results/tests.txt` (from `code/tests.py`) |
| Checklist (`checklist_filled.tex`) | `code/make_appendix.py` | `tpl/nips/checklist.tex` |
| `results/main/summary.csv`, `split_level.csv` | `code/aggregate.py` | `results/main/raw/*.csv.gz` (from `code/run_grid.py`) |
| `results/ablate_summary.csv`, `shift_summary.csv` | `code/aggregate_extra.py` | `results/ablate/raw`, `results/shift/raw`, main `split_level.csv` |
| `results/contrasts.csv` | `code/contrast.py` | main `split_level.csv` |
| `results/floor.csv` | `code/floor_analysis.py` | raw data |

Result files carry the code revision (`rev` column = hash of `bp.py` + `run_grid.py`) and `results/main/config.json` the full configuration; `aggregate.py` / `aggregate_extra.py` assert that all raw files have the same revision (`7dabafc6fa54`) and the expected set of files. Dev-tuning files (`results/dev`) have no `rev` column: they were produced by an earlier revision of the same code, before the `cvshrink` estimator (added to `run_grid.py` after the pilot and before the main grid) existed; the quantities they contain (`random-irt`, `anchor-mix*`, `random-mean`, `random-cvdiff`) are computed by code that did not change.

## What happened during the work (honest log)
* A first launch of the dev tuning used 38 processes on the 4 usable cores and was killed before finishing; it was redone with 4 processes and a lighter grid (`light=True`).
* The pilot (3 benchmarks, 1 split, 10 replicates) showed that plain CV-IRT pays variance at small $n$; the `cvshrink` estimator was added after it and before the main grid. Pilot outputs were deleted (not used for any reported number).
* Dev tuning grid was extended once (`lam_t` 0.01, 0.03) after seeing that 0.1 was on the grid boundary.
* The ablation `lamt0.01`/`lamt0.03` tags were added to `ablate.py` after the first ablation run, using the same code revision.
* A per-split scatter figure was drafted and dropped (not informative); the code was removed.
* Not done: methods with learned selection policies (active evaluation acquisition), continuous-score methods, real temporal splits (no release dates in the data), a data-driven rule to choose between estimators, validation of design-based standard errors for the CV estimators.

## Literature and access notes
* The starter-literature papers were cited from the bibliographic information and summaries given in the task text; their full texts were not retrieved or read. Searches performed (title-level, via the provided literature search tool): "Prediction-powered inference", "Efficient Benchmarking of Language Models", "PPI++" (not found, not cited), "Double/debiased machine learning". Classical textbooks (Cochran; Särndal et al.; Lord; Reckase) are cited from memory for standard facts.
* The task's prohibition on accessing the already-published paper on this question was respected: no search for it was made, and nothing that discusses or reproduces it was knowingly encountered.
* The NeurIPS 2026 template was downloaded from the official `media.neurips.cc` link given on the NeurIPS 2026 call-for-papers page.

## Other scripts
`code/inspect_data.py`, `code/explore.py` (data inspection: shapes, accuracy ranges, duplicate rows; printed only), `code/pilot.py` (single-split pilot used before the main grid), `code/check_macros.py` (verifies that all `\V{}` keys exist), `code/dev_analyse.py` (dev-grid summary).

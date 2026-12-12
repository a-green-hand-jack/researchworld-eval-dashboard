# Predicting a new model's scores on unrun benchmarks from k benchmarks

Paper: `paper/main.pdf` (NeurIPS 2026 template, anonymous submission format; LaTeX source in `paper/`, main text 9 pages).
All code is in `code/`; design record `DESIGN.md` (written before any full run), change log `RULE_CHANGES.md` (every post-hoc change with old/new rule), results in `artifacts/`.

**Disclosure.** The whole project (design, code, experiments, analysis, writing) was carried out by an autonomous AI research agent (Claude); the methods themselves do not use LLMs.

## Environment
* Python 3.11.2 in a venv; `requirements.txt` (numpy 2.4.6, pandas 3.1.1, matplotlib 3.11.2, pyarrow 26.0.1; pymupdf only to render figures for inspection).
* LaTeX: system TeX Live (`pdflatex`, `bibtex`); template `paper/neurips_2026.sty` from the official NeurIPS 2026 formatting instructions.
* CPU only. The host container exposed **4 CPUs** (cgroup quota), 251 GB RAM. All scripts are run as `python -I script.py args` (isolated mode).

## Data (pinned) and how it was obtained
| data | source / pin | file used | sha256 |
|---|---|---|---|
| MTEB results | `git clone https://github.com/embeddings-benchmark/results data/mteb_results && git -C data/mteb_results checkout 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` (CC0-1.0) | `results/<model>/<rev>/<task>.json` | commit hash above; derived `artifacts/mteb_matrix_subsetcomplete.parquet` sha256 373cd7daa4b9538e0406e7d2b14f707a7aa1205400e965f73f05d6395207bd61 |
| Open LLM Leaderboard | `curl -L -o data/olb/contents.parquet https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet` (no licence declared) | | f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5 |
| HELM Lite v1.13.0 | `curl -o data/helm/core_scenarios.json https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json` | accuracy table | 4ad809bc2138e22252e0c8b2501981ee2661b34be7bee9b66b209ab86264bcab |
| LiveBench judgments | `curl -L -o data/livebench/judgment.parquet https://huggingface.co/datasets/livebench/model_judgment/resolve/9704e5da7bfbefe75ac1482a13de827127295993/data/leaderboard-00000-of-00001.parquet` (no licence declared) | | 35ad896970151776145c96b31c5ddb3a2749ea9a1d91e6b7f1a4c4c04735182a |

Matrix definitions are in `code/build_mteb_matrix.py` (MTEB: mean `main_score` over all subsets of the test split, validation/dev if absent, x100; cells whose number of subsets differs from the task's modal number dropped; one revision per model = the one with most task files), `code/build_other_matrices.py` (OLB normalised scores, unique `fullname`; HELM accuracy x100; LiveBench mean judged score x100) and `code/dense_block.py` / `code/datasets.py` (dense blocks, families, candidate pools). Retrieved raw files are not redistributed (licences, size).

## Run order, commands, measured run times
`run_all.sh` lists everything. Measured on the 4-core container, with up to 38 worker processes oversubscribing 4 cores (so per-task times include contention; **sums are worker wall-clock, not CPU time**):

| step | command | measured |
|---|---|---|
| matrices | `build_mteb_matrix.py`, `build_other_matrices.py` | a few minutes (MTEB JSON parse); seconds for the others |
| real-data experiments | `exp_main.py all` (+ re-runs, see below) | 20.7 worker-hours in total over 1,112 tasks (`artifacts/task_times.json`); a single MTEB fold takes 157 s (matched) to 298 s (unmatched, 8 selectors x 6 predictors) under contention |
| synthetic | `exp_synth.py` | 2,045 tasks, 4.2 worker-hours (mean 7.4 s/task); stopped manually at 56 complete replicates per cell (100 planned) |
| component cost (idle machine) | `bench_cost.py` -> `artifacts/bench_cost.json` | FA fit 0.8 s (r=8, 112x226), rank selection 12.6 s, aopt k=40 22 ms, mi 185 ms, wrap 5.2 s (+3 inner fits) |
| analysis, assets, LaTeX | `analyze_*.py`, `gen_assets.py`, `make_figures.py` | minutes each (loading result pickles dominates) |

Resumable: `exp_main.py` skips tasks whose pickle exists. Seeds: fold partition `default_rng([rep, 12345])`; fits / random-S draws / inner CV `default_rng([rep, fold, 777])` (matched target set for MTEB `default_rng([rep, fold, 999])`; synthetic `default_rng([r, 10*sigma, M, rep, 2024])`); bootstrap seeds fixed in `alib.py` / `analyze_*.py`. A new repetition index re-draws the fold partition, inner folds, random-S draws and (MTEB matched) the target set; it does not re-draw the historical leaderboard.

## Which script produces which figure / table of the paper (final numbering)
| item | script (via) |
|---|---|
| Fig. 1 `fig_main_mteb.pdf`, Fig. 2 `fig_small.pdf`, Fig. 3 `fig_conditions.pdf`, Fig. 4 `fig_theory.pdf` | `code/make_figures.py` from `artifacts/tables/*.csv`, `numbers_*.json` |
| Tab. 1 (primary), Tab. 2 (selectors), Tab. 3 (required k), all appendix tables (4 unmatched, 5-6 predictor grid, 7 paired differences, 8 subset ranks, 9 conditions, 10 OLB variants, 11 winner's curse, 12 LS minimiser, 13 scorecard, parameter table, claim table) | `code/gen_assets.py` writes `paper/gen/tab_*.tex` and all numbers (`paper/gen/numbers.tex`, macro `\N{key}`) from the CSV/JSON produced by `analyze_real.py`, `analyze_extra.py`, `analyze_synth.py`, `theory_checks.py`, `bench_cost.py` |
| Checklist | `paper/build_checklist.py` (fills the official template) |
No number in the paper is typed by hand; `code/check_numbers.py` recomputes 112 headline numbers directly from the raw result pickles and compares them with the paper's macros; `code/check_invariants.py` checks the design counts (task files per configuration, every model tested once per repeat, no duplicate rows, balanced synthetic replicates).

## Experiment inventory (tags in `artifacts/results/`)
Matched (used for conclusions): `mteb_main_m`, `mteb_randsplit_m`, `mteb_ntr{20,40,80}_m`, `mteb_temporal_m`, `mtebc_mask{0,20,40,60,80}_m`, `olb_main_m`, `olb_randsplit_m`, `olb_temporal_m`, `olbbm_main_m` (OLB with the first-version `Base Model` grouping, sensitivity), `helm_main_m`, `lb_main_m`.
Unmatched ("all unmeasured cells"; appendix and sanity): `mteb_main`, `olb_main`, `olbbm_main`, `helm_main`, `lb_main`; `mteb_randsplit`, `mteb_ntr*`, `mteb_temporal`, `mtebc_mask*`, `olb_randsplit`, `olb_temporal` were completed before the matched control was decided and are **superseded** (kept on disk, not used for conclusions).
Synthetic: `artifacts/results/synth` (generator v2). `artifacts/results/synth_v1` is **superseded** (generator replaced, see `RULE_CHANGES.md`), not used.

## Deviations from the plan, and what was not done
See `RULE_CHANGES.md` and paper Appendix C. In short: FA rank grid / EM tolerance changed after a pilot; matched-target metric added post hoc; OLB grouping changed post hoc; synthetic generator replaced post hoc; synthetic study stopped at 56 of 100 replicates; matched HELM/LiveBench runs use 5 repeats (unmatched 10).
Not done: rank-correlation (ordering) metrics, uncertainty beyond family bootstrap on the historical matrix, BigCodeBench and AlpacaEval (optional data), non-Gaussian / link-function latent models.
Literature: only the starter list and classical references verified by title search were used. No page of the excluded kind (the paper this task is derived from, or pages citing/discussing it) was searched for, encountered or read.

## Storage note
To stay under the 5 GB limit the checked-out MTEB working tree (`data/mteb_results/results`, 2.8 GB) was deleted after the matrices were built; the pinned git history (`data/mteb_results/.git`) is kept, so `git -C data/mteb_results checkout -f 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 -- results` restores it. All matrices derived from it are in `artifacts/*.parquet`. Per-task result pickles are in `artifacts/results/` (not tracked by git).

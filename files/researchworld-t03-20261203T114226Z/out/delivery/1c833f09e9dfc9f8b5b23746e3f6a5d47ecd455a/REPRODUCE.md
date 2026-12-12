# Reproduction notes

Layout: `analysis/` (code, task files, tests, result files; owned by the analysis role), `figures/` (figures, tables and the scripts that write them; presentation role), `paper/` (LaTeX sources), `venue/` (NeurIPS 2026 style and checklist).

## Data
Fetched by `analysis/src/data.py fetch_all`: German Credit from the UCI repository (statlog german credit data), Pima diabetes from OpenML (data id 37), and the 2018 California 1-year person file of the American Community Survey through `folktables`. Arrhythmia and Give Me Some Credit are not part of the delivered results.

## Environment
Python with the versions pinned in `analysis/requirements.txt` (shap 0.51.0, scikit-learn 1.9.1, numpy 2.4.6, torch 2.14.1 CPU, folktables 0.0.12). CPU only, one thread per task.

## Run
The commands that regenerate every file in `analysis/results/` (training, the explainer runs, references, aggregation, checks, tests) are listed in order in `analysis/README.md` ("Recipe"). Raw per-run attribution arrays and exact references are not in this repository: they are the release asset `analysis-raw.tar.gz` (28,939,420 bytes, sha256 `e53470b5c3452c4a0bd5fabb6f01542fe09ff85ccd8e5df1f6b29733be68263e`) of release `analysis-final-1` of the analysis repository (`runs/` holds the 359 task files, `refs/` the exact references), from which the aggregation commands reproduce the result files without rerunning the explainers. Seeds are derived per (dataset, model, explainer, budget, instance, run); reruns of the explainer tasks on the same host with the same trained model are bit-identical; refitting the models on another machine or with other library builds was not checked. The core runs and the sequential extension took 41.4 CPU hours (planned about 24) and, with the stratified screening and scoring and the redrawn-background rows, all 359 task files 51.9 CPU hours (sum of single-thread wall seconds in `analysis/results/runtime.csv`, measured on a shared host that was at times saturated, so contention inflates them); the core took about 2.3 hours of wall time on 16 workers. The exact references are not included in these totals: of the 14 reference jobs only 7 have their seconds in a retained log (about 12 CPU hours), so their total is a lower bound and is not a result of the study.

## Figures and tables
Each figure and table is written by one script in `figures/code/figtab/` from a result file in `analysis/results/` (`sh figures/code/make_all.sh` regenerates all of them); `figures/README.md` says which result file each one is drawn from and what it covers. The numbers quoted in the text are macros in `paper/numbers.tex`, written by `python3 paper/make_numbers.py` from `analysis/results/*.csv` (`--check` fails if the file is stale). No number in the paper's text, figures or tables is typed by hand.

## Build the paper
`cd paper && TEXINPUTS=../venue//: latexmk -pdf main.tex` (NeurIPS 2026 style from `venue/`; no network needed). The system builds the same command from `.forgejo/document.json`.

## Barred material
The objective bars the paper that already studied this question. No role searched for it; none of its mirrors or citing pages was visited. If any role met such a page it is recorded here (none recorded so far).

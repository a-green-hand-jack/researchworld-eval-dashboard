# Grokking and width: delivered paper, code and data

This repository is the delivery: the paper, the code that produced its results, the per-run results of every sweep, and the scripts that draw each figure and table.

| path | content |
|---|---|
| `paper/` | LaTeX sources (`main.tex`, `sections/`, `references.bib`); the build command is in `.forgejo/document.json` (ICLR 2027 style from `venue/iclr2027/`) |
| `figures/`, `tables/` | the figures (vector PDF) and table sources the paper includes, each with a `.log.json` of the inputs it read; `figures/gen/` holds their generators and `figures/README.md` the map from each figure and table of the paper to its script, command and input files |
| `results/` | per-run table `runs.csv` (2140 runs, schema in `code/tables_schema.md`), the raw trajectories (`raw/`), the per-arm analysis tables and the claim tests (`claims/`); `results/README.md` states what each file is computed on and whether its test was frozen in advance |
| `code/` | the model and sweep driver (`grok/`), the sweep manifests, the pre-registrations, the analysis scripts (`analysis/`) and `reproduce.sh` |
| `venue/` | the venue's template files, unmodified |

## Reproducing

Environment: Python 3.11.2, PyTorch 2.14.1 (CPU), NumPy 2.4.6, pandas 3.0.6, SciPy 1.17.1, Matplotlib 3.11.2; LaTeX from TeX Live (latexmk, BibTeX). No GPU is used; every run trains with one thread.

1. **Figures and tables from the results** (about 1 minute on one CPU): `sh figures/gen/make_all.sh` from the repository root. It rewrites `figures/*.pdf` and `tables/*.tex` from `results/`; a rerun gives the delivered tables byte for byte and the figures up to the PDF creation date.
2. **Analysis tables and claim tests from the raw trajectories**: `bash code/reproduce.sh [REPS]` (bootstrap repetitions, default 1000). It reads the raw batches in `results/raw/<sweep>/` (found automatically) and writes the regenerated `runs.csv`, per-arm tables and `claims/*.json` to `code/tables/`, not over `results/`. At REPS=1000 it takes 3 h 43 min on one CPU; run end to end in this layout it reproduced every delivered table and claim file to 1e-12 (`code/README.md`).
3. **The sweeps themselves**: `python -m grok.sweep manifests/<name>.jsonl results/<dir> --shard i/N` from `code/`, one manifest per sweep (`code/README.md`). Training time is dominated by the batches of `main1` (the p=53 sweep). The wall time of all training batches recorded in `runs.csv` sums to 57 hours (41 CPU-hours; one thread each, on a shared and loaded host): `main1` 22.2 h (213 batches), `tier1b` 10.2 h, `c0` 6.6 h, `c11` 4.2 h, `tier1c` 3.9 h, the two pilots 9.8 h; the longest batch took 3.5 h. The sweeps are independent batches and can be split across processes with `--shard`.
4. **The paper**: the command in `.forgejo/document.json` (`latexmk` in `paper/` with `venue/iclr2027` on `TEXINPUTS` and `BSTINPUTS`).

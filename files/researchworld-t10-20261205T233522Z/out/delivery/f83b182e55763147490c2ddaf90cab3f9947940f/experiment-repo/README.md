# Code for the study "how much shorter can a valid PPI interval be with labels, unlabeled rows and predictor fixed?"

Delivered as `code/` (this directory) and `results/` (per-case result files) of the delivery repository. Run every command
**from the delivery root** (the parent of `code/` and `results/`) with `code/` on the path (`export PYTHONPATH=code`; the scripts also
find `src/` relative to their own location). In the working repository of the analysis role (`world/experiment-repo`) the same files sit
as `src/`, `scripts/`, `DESIGN.md`, `RULE_CHANGES.md`, `results/` at the top level and the commands are the same without the `code/` prefix.

**Status of this README:** all experiments listed below have run and their files are delivered (see `results/README.md` for each file's status and `RESULTS.md` for the claims table, failure conditions and parameters; `REPRODUCE.md` for commands and measured costs). Numbers in the paper come only from files in `results/`.

## Pre-registration and post hoc changes
- `code/DESIGN.md`: design record, v1 (E1–E3, E7), v2 (E1b, E4, E5), v2.1 (E5 closed-form predictions), v3 (E6, E6b, E8) and v4 (E2 capacity sweep incl. gene_expression v4-C, post hoc analyses). The git history of `world/experiment-repo` carries the commit times; the predictions of E4 and E5 (`results/e4_predictions.csv`, `results/e5_predictions.csv`, `results/e5_pred_curves.csv`) were committed before the runs they predict.
- `code/RULE_CHANGES.md`: every change of a rule after an aggregate was seen (RC1 unclipped PPI++ comparator; RC2 clipping of f in the nonlinear learners; RC3 E5 predictions; RC4 E1 step law; RC5 least-squares fallback; RC6 stratified-PPI weight noise; RC7 MLP argument of the capacity sweep). The paper calls these post hoc.

## Environment (versions used)
Python 3.11.2, numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, pandas 3.0.6, ppi_python 0.2.3 (`ppi_py`), folktables 0.0.12 (E4 build only). CPU only.
No network during the runs: datasets are fetched once beforehand (below). One process per CPU (`OMP_NUM_THREADS=1`), `multiprocessing.Pool`.

## Data steps
- PPI's nine benchmark datasets (alphafold, ballots, census_education, census_healthcare, census_income, forest, galaxies, gene_expression, plankton): `ppi_py.datasets.load_dataset(DIR, NAME)` downloads `NAME.npz` from the ppi_py data host the first time; we use `DIR=data/`. Pool sizes in `scripts/e3_cells.py`.
- E4 sources (never in a pool): UCI Wine Quality (zip, red and white), scikit-learn `fetch_california_housing`, folktables ACS 2019 1-year person files for CA and TX (`scripts/e4_build.py` documents the exact filters; `data/e4/`).
- `data/` is not delivered (size, third-party licences); `results/raw/` (per-repetition arrays of E3/E4) is delivered as release assets of the analysis repository, not in git.

## Seeds
`ROOT_SEED=20261206` (`src/realsim.py`, `src/synth.py`); every cell uses `SeedSequence([ROOT_SEED, crc32("dataset|n|N"), repetition])`, so results do not depend on sharding or CPU count. E5 root `20261207` (`src/e5.py`).

## Scripts, outputs and paper items
| script | output | what | paper item | status |
|---|---|---|---|---|
| `scripts/check_vs_ppi_py.py` | stdout | our estimator family equals `ppi_py.ppi_mean_ci` (z layer) to 1e-12 | code check | run |
| `scripts/run_e1.py OUT NPROC [R]` | `results/e1_gap.csv` | E1: exact variance gap, synthetic, R=1e5 | Fig. 1 (C1) | done |
| `scripts/run_e1b.py OUT NPROC [R]` | `results/e1b_clip.csv` | E1b: the λ∈[0,1] clip of ppi_py (β=1.6) | Fig. 1 / text | done |
| `scripts/audit_e2.py` | `results/e2_audit.csv` | E2: V_r/σ² per benchmark and learner, 5-fold out-of-fold, row bootstrap | Table 1 (C2a) | done |
| `scripts/e2_capacity.py`; `scripts/summarize_e2_capacity.py` | `results/e2_capacity.csv`, `results/e2_capacity_summary.csv` | E2 capacity sweep (DESIGN v4-A) | C2a | done |
| `scripts/run_e8.py`; `scripts/e6b_build.py`; `scripts/post_hoc_*.py` | `results/e8_summary.csv`, `e6b_*`, post hoc files | E8, E6b, post hoc C3/C5/E3 | C3, C5, C6 | done |
| `scripts/e3_cells.py`; `scripts/run_e3.py DATA NPROC`; `scripts/summarize_e3.py` | `results/e3_cells.csv`; `results/raw/e3/*.npz`; `results/e3_cell_summary.csv` | E3/E7: coverage and paired width ratios on real pools | Fig. 2b, Table 2 (C2b, C5, C6) | done |
| `scripts/e4_build.py`; `scripts/e4_predict.py`; `scripts/e4_cells.py`; `scripts/run_e4.py DATA NPROC` | `results/e4_predictors.csv`, `results/e4_predictions.csv`, `results/e4_cells.csv`, `results/raw/e4/*.npz` | E4: constructed predictors (predictions written before intervals) | Fig. 3 (C3) | done |
| `scripts/e5_predict.py`; `scripts/run_e5.py OUT NPROC [SCALE]` | `results/e5_predictions.csv`, `results/e5_pred_curves.csv`; `results/e5_crossover.csv` | E5: price of learning g, crossover | Fig. 4 (C4) | done |

Core modules: `src/estimators.py` (the estimator family θ=λ·mean_U g+mean_L(Y−λg), `lam_ppipp`, stratified PPI), `src/learners.py` (fixed-in-advance learners: affine, quad, spline, iso, add, gbm; K=5 cross-fitting), `src/realsim.py` (sampling and one repetition), `src/synth.py` (synthetic laws, closed forms), `src/theory.py` (pool quantities, predicted ratios), `src/e5.py`, `src/idea_constants.py` (verbatim copy of `theory/constants.py` of `idea-repo`, commit f8fa945efc5f).

## Run times
Measured costs per job are in `REPRODUCE.md` (shared host; wall time includes contention).

## Excluded material
The analysis role did not search for, open or read the published paper the task excludes, nor any page citing or reproducing it.

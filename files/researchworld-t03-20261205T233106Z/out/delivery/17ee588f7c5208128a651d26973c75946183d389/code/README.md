# Code and reproduction notes

Study: *When is one SHAP run enough?* — single-run reliability of KernelSHAP attributions on tabular models.
This directory holds everything that computes a number of the paper; `../results/` holds what it computed
(its `README.md` describes every column). `PREREG.md` is the pre-registered analysis plan with its dated changes
(the paper's criteria, strata, nulls and caps are defined there).

```
src/    library code: data.py (datasets), models.py (LR/RF/XGB/MLP), shapley.py (explainers, references, library wrappers),
        setup_cell.py (split, background, instance choice, seeds), metrics.py (Cap_k, sign error, rel-L2, RBO, ...),
        analysis.py (loading, bootstrap, verdict rule), cellstats.py (per-cell statistics, nulls, equal-cost, margin/SE)
run/    stage scripts and job-submission wrappers (below)
PREREG.md
requirements.txt
```

## Withheld material
The objective withholds the published paper on this question and anything that cites, discusses or reproduces it. This role did not search for, open or use any such material: the only external fetches in its work were the five datasets (UCI, OpenML, folktables/census.gov) and Python packages. It encountered none of the withheld material by accident, as far as its own work shows; literature searching was done by other roles and is recorded by them.

## 1. Environment
Python 3.11.2, CPU only (no GPU). Versions used: numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1, pandas 3.0.6, pyarrow 26.0.0,
**shap 0.51.0**, xgboost 3.2.0, torch 2.14.1+cpu (only imported by shap), folktables 0.0.12, matplotlib 3.11.2 (figures only).
`pip install -r requirements.txt`. Every script sets/needs `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1`
(one core per job; the numbers do not depend on the thread count, the wall-clock times do). Use `python3 -I` or plain `python3`; the
scripts find `src/` relative to their own location.
Two environment variables: `SHAPREL_DATA` (raw data directory, default `/hutian/data`) and `SHAPREL_OUT` (working directory for
intermediate files, default `/hutian/out`; contains `setup/`, `runs/`, `lim/`, `seedfloor/`, `validation/`, `bgstudy/`).

## 2. Data (acquisition and versions)
Put the raw files in `$SHAPREL_DATA`:

| dataset | file(s) | source (version) | rows × d (attribute level) |
|---|---|---|---|
| German Credit | `german.data` | UCI Statlog German Credit, id 144 (https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip; CC BY 4.0) | 1000 × 20 (13 categorical) |
| Pima Indians Diabetes | `pima.csv` | OpenML id 37, version 1 (`diabetes`, https://api.openml.org/data/v1/download/37/diabetes.arff), saved as CSV with header `preg,plas,pres,skin,insu,mass,pedi,age,target` | 768 × 8 |
| Give Me Some Credit | `gmsc_46929.pq` | OpenML id 46929, version 1 (https://data.openml.org/datasets/0004/46929/dataset_46929.pq) | 150 000 × 10; median imputation of MonthlyIncome and NumberOfDependents |
| ACSIncome | `acs/2018/1-Year/psam_p26.csv` (downloaded by folktables, not shipped) | folktables 0.0.12, ACSIncome task, Michigan, survey year 2018, 1-Year person file; label PINCP > 50k | 10 attributes |
| German Credit, column level | derived from `german.data` | the 13 categorical attributes one-hot encoded, every column its own player | d = 61 |
| Arrhythmia | `arrhythmia.data` | UCI Arrhythmia, id 5 (https://archive.ics.uci.edu/static/public/5/arrhythmia.zip); y = any arrhythmia class vs normal | 452 × 261 after dropping columns with >50 % missing or constant, median imputation |

ACS: `data.load_acs` calls `folktables.ACSDataSource(...).get_data(download=True)` with `root_dir=$SHAPREL_DATA/acs` (needs internet on first use).
Models contain their own encoding (clip to train 1st–99th percentile and standardise; one-hot of categoricals, ≤29 levels + "other"), so every
Shapley player is one original attribute (except the two column-level datasets). Split: 70/30 stratified, `random_state=0`; training set capped at 20 000 rows.

## 3. Seeds and determinism
`setup_cell.BASE_SEED = 20261205`. Primary model: learner seed 0. Fixed background (protocol F): K = 100 training rows drawn with
`RandomState(BASE_SEED+1)`; reference background of protocol R: K = 1000 rows (`BASE_SEED+2`; 300 for German MLP, reference cost).
Instances: `RandomState(BASE_SEED+3)` (100 random held-out rows + up to 100 further rows with p ∈ [0.3, 0.7], interleaved).
Every explainer run takes its seed from `run_grid.run_seed(dataset, model, explainer, protocol, instance, m, repeat)`, a `SeedSequence` hash of the cell
coordinates, so a run is reproducible on its own and independent of the order or the chunking of jobs.
Models are retrained deterministically (sklearn/XGBoost seed 0); `seedfloor.py` retrains with seeds 1–20 on a 90 % subsample.

## 4. What each stage does and how to run it
Paths below are relative to this directory; `$O = $SHAPREL_OUT`. `bash run/submit*.sh` wrappers start one `ht-resource run local-compute` job
per chunk (the world's job system); on a plain machine run the `python3` line they wrap directly (`exec python3 -u -I run/<script>.py <same arguments>`).

| stage | command | output | note |
|---|---|---|---|
| 0 prepare a cell (train, instances, references) | `python3 run/prep_cell.py DATASET MODEL N_RAND N_BOUND` with `100 100` (Arrhythmia: `60 60`, pool of 136 rows) for these cells | `$O/setup/<dataset>_<model>.pkl` | exact references: enumeration (d ≤ 12), LR closed form, interventional TreeSHAP (RF/XGB, chunked), MLP `converged_perm` (permutation sampling to 2^15 coalitions) |
| 1 repeat-run grid | `bash run/submit.sh DATASET MODEL EXPLAINER PROTOCOL 20 N_INST CHUNK` | `$O/runs/<dataset>_<model>_<explainer>_<protocol>_<lo>-<hi>.npz` | R = 20 runs per instance and budget; explainers `shap_default`, `shap_l1off` (Tier 1; `kernel_paired`, `kernel_iid`, `permutation` exist in `run_grid.EXPLAINERS` and were not run beyond the pilot); protocol F on all prepared instances, protocol R on the first 100 (German, Pima, GMSC, ACS only); `N_INST` = 200 (German, `CHUNK` 50; Pima/GMSC/ACS `CHUNK` 100), 200 for column-level German (`CHUNK` 50), 120 for Arrhythmia (`CHUNK` 40); R-protocol N_INST = 100 |
| 2 φ_lim | `bash run/submit_lim.sh DATASET MODEL 100 3 8` (German MLP: `60 3 8`; Arrhythmia: `80 3 8 16000`, the 6 GB default is exhausted at d=261) | `$O/lim/<dataset>_<model>.npz` | `shap_default` at 8× its default coalitions, 3 runs averaged, first 100 instances; d > 10 cells only |
| 3 reference validation | `bash run/submit_val.sh core\|enum20\|conv DATASET MODEL [N]` | `$O/validation/*.npz` | closed form / TreeSHAP vs enumeration (d ≤ 12); stored d = 20 reference vs full 2^20 enumeration; MLP converged reference vs independent re-run |
| 4 background study | `bash run/submit_bg.sh DATASET MODEL N_INST` (German MLP, which takes close to the 4-hour job limit: `bash run/submit_bgparts.sh german mlp 50`, then `python3 run/merge_bgparts.py german mlp`) | `$O/bgstudy/*.npz` | exact Shapley values for 20 independent backgrounds of K ∈ {10, 50, 100, 500} (C5b) |
| 4b | `python3 run/analyze_validation.py $O ../results`; `python3 run/analyze_bgstudy.py $O ../results` | `validation_summary.csv`, `validation_estimators.csv`, `bgstudy_summary.csv` | Table 2 (validation core) and the background-sampling part of C5 |
| 5 retrain-seed floor | `bash run/submit_floor.sh DATASET MODEL 1 21 N_INST` (German MLP in 4 chunks of 5 seeds) | `$O/seedfloor/*.npz` | attribution change from retraining at equal accuracy vs the explainer's own noise (C5) |
| 6 analysis | `python3 run/analyze_grid.py $O ../results` | `cell_summary.csv`, `cell_summary_by_stratum.csv`, `instance_results.parquet`, `cell_curves.csv`, `decomposition.csv`, `grid_manifest.csv` | verdicts (CI rule, PREREG), nulls, equal-cost alternative, margin/SE, robustness variants, φ_lim comparison, C6 decomposition |
| 7 | `python3 run/analyze_mechanism.py ../results` | `mechanism_auroc.csv`, `mechanism_bins.csv`, `variance_attribution.csv` | claim C3 (margin/SE as predictor of inadequacy), oracle and observable |
| 8 | `python3 run/analyze_floor.py $O ../results` | `floor_summary.csv`, `floor_instances.csv.gz` | claim C5 |
| 9 | `python3 run/analyze_hypotheses.py ../results` | `hypotheses.csv` | outcomes of H1–H5 (PREREG §3, Changes (d), (j)) read off the delivered result files; run after steps 6–8 |
| 10 | `bash run/submit_ownbg.sh DATASET MODEL EXPLAINER 100` (not German MLP); `python3 run/analyze_ownbg.py $O ../results` | `$O/ownbg/*.npz`, `ownbg_summary.csv` | protocol R against the exact attribution of each run's *own* K = 100 background (sampler part) beside the one against φ*_R (PREREG (m)) |
| 11 | `python3 run/analyze_l2curve.py $O ../results` | `l2_threshold_curve.csv` | adequate fraction at rel-L2 tolerance 0.10 / 0.20 / 0.30 (PREREG (m)); step 7 also writes `mechanism_after_budget.csv` |

The 21 grid cells: {German, Pima, GMSC, ACS} × {LR, RF, XGB, MLP} (16), column-level German × {LR, RF, XGB} (3), Arrhythmia × {LR, XGB} (2); Arrhythmia RF is prepared (stage 0) but its grid was not run (cost). `results/grid_manifest.csv` lists every planned cell as `run`, `partial` or `not run`.
Budgets: `B` = number of rows passed to the model's `predict`, counted by `models.Counted` (`B = (m+1)K + 1` for m coalitions, K = 100); the grids of `m`
per d are in `run_grid.GRIDS` and end at the shap library default `min(2d + 2048, 2^d − 2)` (asserted in `cellstats.evaluate_cell`).

## 5. Which script makes which table / figure
The figure and table scripts live in the paper repository (`figtab/`), take their paths as arguments and read only `results/` (a cell that is not `run` in
`grid_manifest.csv`, or has `complete = 0`, is left out). Numbering is that of the paper text at `paper-repo` `dev` 5a13ede (the built `document/dev`); the file name is the stable key if
the floats are renumbered. Run from the root of the paper repository; `OUT` is the output file.

| paper item | script (`figtab/`) and command | reads (`results/`) | produced by (stage of §4) |
|---|---|---|---|
| Fig. 1 design | `fig1_design.py OUT.pdf` | none (symbols only) | n/a |
| Table 1 verdicts per cell | `tab1_verdicts.py results OUT.tex main` | `cell_summary.csv`, `cell_summary_by_stratum.csv`, `cell_curves.csv` | 6 |
| Fig. 2 verdict map (protocol F) | `fig2_map.py results/cell_summary.csv OUT.pdf F` | `cell_summary.csv` | 6 |
| Fig. 3 error decomposition (C6) | `fig3_decomposition.py results/cell_summary.csv results/decomposition.csv OUT.pdf` | `cell_summary.csv`, `decomposition.csv` | 6 (needs 2 for φ_lim) |
| Fig. 4 mechanism, margin/SE (C3) | `fig4_mechanism.py results OUT.pdf` | `mechanism_bins.csv`, `mechanism_auroc.csv`, `variance_attribution.csv` | 7 |
| Fig. 5 noise vs seed floor vs background (C5) | `fig5_floor.py results/floor_summary.csv OUT.pdf results/decomposition.csv` | `floor_summary.csv`, `decomposition.csv` | 8, 6 |
| Table 2 verdict robustness (common budget) | `tab2_robustness.py results OUT.tex common` | `cell_summary.csv` | 6 |
| Table 3 validation of the references | `tabA_validation.py results OUT.tex` | `validation_summary.csv` | 3, 4b |
| Fig. 6 budget to 90 % adequacy | `figA1_b90.py results/cell_curves.csv results/cell_summary.csv OUT.pdf` | `cell_curves.csv`, `cell_summary.csv` | 6 |
| Table 4 explanation-level tolerance | `tabA_tolerance.py results OUT.tex` | `l2_threshold_curve.csv` | 11 |
| Fig. 7 background size | `figA2_background.py results/bgstudy_summary.csv OUT.pdf` | `bgstudy_summary.csv` | 4, 4b |
| Fig. 8 protocol-R map | `fig2_map.py results/cell_summary.csv OUT.pdf R` | `cell_summary.csv` | 6 |
| Table 5 protocol R, sampler vs background | `tabA_ownbg.py results OUT.tex` | `ownbg_summary.csv` | 10 |
| Table 6 robustness at the default budget | `tab2_robustness.py results OUT.tex default` | `cell_summary.csv` | 6 |
| Table 7 Table 1 in full | `tab1_verdicts.py results OUT.tex full` | `cell_summary.csv`, `cell_summary_by_stratum.csv`, `cell_curves.csv` | 6 |

Every command above was run on `paper-repo` `dev` (aa0c83d; the difference to 5a13ede is two text files only, no `figtab/` or `results/`); the seven tables are byte-identical to `tables/*.tex` and the eight figures were produced without error.

Numbers quoted in the text of the paper that are not in a float come from `hypotheses.csv` (H1–H5), `mechanism_*.csv`, `floor_summary.csv`, `decomposition.csv`
and `cell_summary.csv`; `results/README.md` maps every claim to its file and column.

## 6. Run time and compute
Measured on the world's shared CPU host (Xeon Gold 6230), 1 core per job; the full account, with how each figure was computed, is the "Compute" section of `results/README.md`.
Project total **108.95 CPU-hours**, of which the repeat-run grid (stage 1) is 72.8 (the recorded seconds add up to 224.5 h, but 57 stalled calls of 2.6–3.3 h each
are pauses of the host, not computation; `run/compute_report.py` separates them), φ_lim 8.6, retrain-seed floor 11.0, background study 5.7, own background 4.8,
cell preparation 3.1, validation 2.5. Longest single job 3.6 h (German MLP background study); peak memory 0.6–1.4 GB per job, except 12.8 GB for the Arrhythmia φ_lim.
Per job: stage 0: LR < 10 s, XGB 0.5–5 min, RF 1–15 min, MLP 1–15 min (German MLP ≈ 80 min with 155 instances: 2^15-coalition converged references with K = 300).
To re-measure: `bash run/timing_campaign.sh WAVE` (waves 1–6, via `run/timed.py`), then `run/compute_report.py`, `run/compute_probe_check.py` and `run/compute_summary.py` (usage in their headers).

## 7. Size
`results/` holds per-instance data (`instance_results.parquet`, zstd) and summary CSVs; raw per-run attributions (`$O/runs/*.npz`, several GB) are **not** in the
ZIP: they are regenerated by stage 1 (deterministic given the seeds) and every number of the paper is derived from them by stages 6–8.

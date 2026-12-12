# Repeat-run reliability of Shapley feature attributions — code, per-case results, reproduction

Everything here is produced by the scripts in `scripts/` from the public datasets; nothing is typed in by hand. Column definitions: `results/COLUMNS.md`.

## What is computed
* **Target.** Interventional (marginal) Shapley values, 100 fixed background rows (`M_BG` in `src/common.py`), players = raw attributes (tree models and categoricals use ordinal codes; LR/MLP one-hot encode inside the model, so the explained function is always a function of the raw attributes), explained output = P(positive class).
* **Budget unit.** Evaluations of the model: `n_sampled_coalitions × 100`. `used` = number of distinct coalitions the estimator evaluated in a run (for `shap` this is `nsamplesAdded`, which includes the enumerated strata; the requested budget `n_coal` can differ from it when strata are enumerated whole); `evals` = `used × 100`. Wall-clock per run is in `runs.parquet`.
* **Estimators.** `E1` = `shap.KernelExplainer` 0.51.0 with `l1_reg=False` (row P: pure sampling noise). `E1d` = the same library at its default budget `nsamples="auto"` = 2d+2048 (capped at 2^d−2) **with its default `l1_reg="num_features(10)"`** (row D, as deployed; d > 10 only; for d ≤ 11 the default enumerates fully and is deterministic). `E2` = Covert & Lee (2021) unbiased paired Kernel SHAP, our reimplementation (`UnbiasedKS`), `l1_reg` n/a (row P).
* **References.** exact enumeration of all 2^d coalitions (all instances for d ≤ 16; for German d = 20 and PublicCoverage d = 19 the 12 first random-pool instances only); otherwise the mean of two independent E1 runs at 65,536 coalitions, called "reference" with its measured floor (`ref_floor_*`). `ref_exact` marks which. `results/treeshap/` holds interventional TreeSHAP (shap 0.51) for the GBT cells: it is exact for the raw-margin output (checked against our enumerator, relative L2 ≈ 1e-6) but **not** for the probability output (it differs from exact enumeration by ≈ 0.06–0.12 relative L2), so it is not used as a reference for P(1).
* **Metrics.** top-k flip probability `q_k(x)` = U-statistic over all R(R−1)/2 = 435 run pairs of 30 runs; `qref_k` = P(top-k of a run ≠ top-k of the reference); relative L2 normalised by ‖reference‖; cell means with a 95% percentile bootstrap over instances (1000 resamples). A cell is "reliable for k" if mean q_k ≤ 0.05 and the CI upper end ≤ 0.10.
* **Instances.** per (dataset, model): 60 random held-out test rows (`pool`) + the 20 held-out rows nearest p = 0.5 (`bound`); the same test rows for every model of a dataset except `bound`, which depends on the model. Models: L2 logistic regression, XGBoost (200 trees, depth 4), MLP (64,64).
* **Datasets** (`results/datasets.csv`): German Credit (UCI, d = 20), ACS Employment (d = 16), ACS PublicCoverage (d = 19), ACS Income (d = 10), Give Me Some Credit (OpenML 46929, d = 10), Pima (OpenML 37, d = 8). ACS: Michigan, 2018, 1-Year, person survey, via `folktables` (Census public-use data).

## Reproduction
```
pip install numpy scipy pandas scikit-learn xgboost shap==0.51.0 folktables pyarrow   # versions: see requirements.txt
export EXP_DATA=./data EXP_ART=./artifacts OMP_NUM_THREADS=1   # raw data and intermediate files
for ds in german pima gmsc employment pubcov acsincome; do python3 scripts/00_prep.py $ds; done  # data, split (seed 0), models, instances
for o in 1 2; do for d in 8 12 16; do python3 scripts/00_prep.py german_d${d}_o$o; done; done    # nested-attribute d-sweep datasets
python3 scripts/01_cost.py <dataset>                           # cost table -> results/cost_<dataset>.json
python3 scripts/02_run.py <dataset> <lr|gbt|mlp> <shard> <nshards>   # core sweep, resumable, one .npz per instance in results/raw/
python3 scripts/03_analyze.py                                  # instance_metrics.csv, cell_metrics.csv, verdicts.csv
python3 scripts/04_diagnostic.py                               # C4: diagnostic_rows.csv, diagnostic_summary.csv, stopping.csv
python3 scripts/05_yardstick.py <dataset> <model>              # C3: results/yardstick/*.npz
python3 scripts/06_validation.py treeshap|margin <dataset>; python3 scripts/06_validation.py stats   # C0 validation
python3 scripts/07_export.py                                   # runs.parquet, reference.parquet, datasets.csv, cost.csv, attribute_names.csv
python3 scripts/08_summaries.py                                # budget_to_criterion.csv (and yardstick_summary.csv / yardstick_ratio.csv once results/yardstick/ exists)
```
Run the scripts from the root of this repository (inputs `results/raw/`, written to `results/`). In the delivery (`paper-repo`) these scripts sit in `code/scripts/` and the result files in `results/`.

### Figure / table → command
Run from the root of the delivery (`paper-repo`), after the result files above exist in `results/`. The generators are in `figures/scripts/` (owned by `figtab-repo`; `figures/scripts/README.md` has the per-float commands and inputs). About 40 s on one core, CPU only.
```
sh figures/scripts/make_all.sh results figures      # Figs 1, 2 (k=3 and k=1), 3, 5; Tables 2 and the datasets table; Fig 4 is skipped with a message while the yardstick files do not exist
```
| Float in the paper | Generator (`figures/scripts/src/`) | Result files it reads (`results/`) | Written by (`code/scripts/`) |
|---|---|---|---|
| Fig. 1 | `fig1_teaser.py` | `runs.parquet`, `reference.parquet`, `instance_metrics.csv`, `attribute_names.csv` | `07_export.py`, `03_analyze.py` |
| Fig. 2 (k=3; k=1 in the appendix) | `fig2_budget_map.py` | `cell_metrics.csv` | `03_analyze.py` |
| Fig. 3 | `fig3_mechanism.py` | `instance_metrics.csv`, `cell_metrics.csv`, `budget_to_criterion.csv`, `datasets.csv` | `03_analyze.py`, `08_summaries.py`, `07_export.py` |
| Fig. 4 (yardstick) | `fig4_yardstick.py` | `yardstick_summary.csv`, `yardstick_ratio.csv` | `05_yardstick.py`, `08_summaries.py`; **not run, so not in the paper** |
| Fig. 5 | `fig5_diagnostic.py` | `cell_metrics.csv`, `diagnostic_rows.csv`, `diagnostic_summary.csv`, `stopping.csv` | `03_analyze.py`, `04_diagnostic.py` |
| Table 2 | `tab2_main.py` | `cell_metrics.csv`, `verdicts.csv`, `datasets.csv` | `03_analyze.py`, `07_export.py` |
| Datasets table (appendix) | `tab1_data.py` | `datasets.csv` | `07_export.py` |

Numbers quoted in the text without a float (Secs. 3.1–3.5, the checklist) come from `cell_metrics.csv`, `verdicts.csv`, `budget_to_criterion.csv`, `diagnostic_summary.csv`, `stopping.csv`, `instance_metrics.csv`, `validation.csv` and `runs.parquet` (column `wallclock_s` for the 61.5 h). `validation.csv`/`validation_long.csv` were recomputed with `06_validation.py stats` on the completed core sweep.

**Reserved material.** The task reserves the published paper on this question and anything citing it. `experiment-repo` ran no literature search and fetched only the public datasets and software packages listed above; it met none of the reserved material.
All randomness is seeded: split seed 0; per-run seeds are `SeedSequence([crc32(label) ...])` of (dataset, model, instance index, estimator, budget index, run) — stored in `runs.parquet` (`seed`). Cost: about 1 CPU-hour per instance for the GBT d ≥ 16 cells, a few CPU-hours per cell for the controls; every job used one CPU. The summed single-process wall-clock of the sampling runs stored in `runs.parquet` (column `wallclock_s`, exact and reference runs not included) is 61.5 h for the sweep delivered here (E1 32.0 h, E2 29.5 h); the total including references, enumerations and model fits was not recorded and is larger. Hardware: CPU only, shared host, one core and 4–16 GB per job.

**Status of the sweep delivered here.** The core sweep (6 datasets x LR/GBT/MLP, 80 instances per cell: 60 pool + 20 boundary; `n_inst` in `results/cell_metrics.csv` is the number in the stratum) is complete: all 18 cells have their raw instances and every result file below was recomputed from them. The within-dataset d-sweep (`german_d{8,12}_o{1,2}`) was only partly run (some `german_d8_*` cells have fewer than 30 instances, the `german_d12_*` cells none), so any d-sweep rows in the result files are partial and must not be read as the d-sweep result. Not run, so no results: the yardstick (`05_yardstick.py`; `results/yardstick/` holds whatever finished and is not summarised for the paper), the near-tie stratum (`09_neartie.py`), leverage/permutation estimators and logit-output sensitivity. Run on a shared host; wall-clock numbers in the cost table are single-process measurements.

## Known properties of the numbers (read before using them)
* The E1 standard error (`se` in `runs.parquet`, E1 rows) is our own construction (multinomial bootstrap over the sampled, not the enumerated, coalitions; 30 resamples). Against exact values it is conservative (mean SE/run-to-run SD 1.4–2.9 at ≥ 127 coalitions, coverage of the exact value 0.936–1.00; cells with exact references only). The E2 SE (CLT over pairs) is calibrated (ratio 0.99–1.03 and coverage 0.938–0.954 at ≥ 127 coalitions; down to 0.85 coverage at 15 coalitions). `results/validation.csv`.
* `shap` E1 at budgets smaller than d−1 distinct coalitions (Pima, 15 coalitions) solves a rank-deficient system: some runs have enormous values (`degenerate_frac`). Relative-L2 means in those cells are meaningless; use `relL2_pair_median` and the top-k columns, which stay valid.
* R2 (`qref*`) on German d = 20 and PublicCoverage d = 19 is against an E1-based reference except on the 12 exact instances (`qref*_exactonly`, `n_inst_exact`). It is partly self-referential for E1.
* E1 bootstrap CI is over instances only (instances are the unit; a run-level resample would bias the U-statistic through duplicate pairs).

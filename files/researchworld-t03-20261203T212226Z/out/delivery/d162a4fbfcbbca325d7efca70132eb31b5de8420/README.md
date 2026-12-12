# How reliable is one run of a stochastic Shapley estimator? An exact-reference study on tabular models

Code, per-instance results and paper (`paper/main.tex`, ICLR 2027 template, double blind) for the study of how
reliable a single run of a stochastic SHAP estimator is as the basis for a tabular model's prediction explanation
under realistic compute budgets. The exact Shapley values are computed for every explained instance (`d <= 20`),
so every stochastic run can be compared with the truth and with a second run.

## What was and was not done

Completed: everything in the paper (five data sets, four model classes, three estimators plus the library default
l1 variant, nine budgets, R = 100 runs per instance and budget, comparison standards, the two-run diagnostic,
validation against the `shap` library) and the high-dimensional stage (Arrhythmia, `d = 262`; real model calls of the
`shap` library, 30 instances x 4 models x 6 budgets plus the default budget x 2 library settings x 16 runs, and a
large-budget stand-in for the truth of 10 runs at 128 d).

Limits (stated in the paper as well):

* Background-resampling noise on German Credit (`d = 20`): not computed because of cost (each draw needs 2^20 x 50
  model calls per instance and 20 draws). The cells appear as `--` in Table "noise" and are missing from the figure.
* The high-dimensional stage has no exact reference (none exists at `d = 262`): it applies the reference-free two-run
  criterion; the "proxy" is the mean of 10 runs at 128 d (a 256 d library call needs about 7 GB twice, hence 10 runs at
  128 d, which has the variance of 5 runs at 256 d) and is itself noisy. It covers one data set, 30 instances per model,
  and budgets up to 64 d, so it does not locate the budget at which 90% of instances are reliable.
* The two ACS tasks and German Credit use 30-40 explained instances instead of 100 (the cost of the 2^d payoff
  tables); their confidence intervals are wider.

No content from the published paper that the task excluded (or anything citing, discussing or reproducing it) was
searched for, opened or read during this work. Searches were limited to the titles of the references in
`paper/refs.bib` (and to the arXiv records of those titles to check author lists); none of them is that paper.

## Environment

Python 3.11.2 (Debian system Python, a virtualenv with the packages listed in `requirements.txt`):
numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, xgboost 3.2.0, torch 2.14.1 (CPU; only
installed for `shap`), shap 0.51.0, folktables 0.0.12, matplotlib 3.11.2. LaTeX: TeX Live with `latexmk`
(`cd paper && latexmk -pdf main.tex`; the PDF is not committed, the repository's build config is
`.forgejo/document.json`). Everything runs on CPU. No GPU.

`pip install -r requirements.txt` is enough; `shap` is used only by `validate_estimators.py`, folktables only to
load the ACS tasks.

## Data (all public; downloaded by `code/data.py` on first use into `$SHAPREL_DATA`, default `/hutian/data`)

| name | source | version used | d | rows used |
|---|---|---|---|---|
| Pima Indians Diabetes | OpenML data id 37 | as downloaded 2026-12 | 8 | 768 (70/30 split) |
| Give Me Some Credit | OpenML data id 46929 (parquet) | as downloaded | 10 | 150 000, 20 000 train / 2 000 test pool |
| ACS Income | folktables 0.0.12 `ACSIncome`, California, 1-year person survey 2018 | Census PUMS 2018 | 10 | 20 000 train / 2 000 test pool |
| ACS Employment | folktables `ACSEmployment`, same file | PUMS 2018 | 16 | 20 000 train / 2 000 test pool |
| German Credit | UCI id 144 (Statlog) | as downloaded | 20 | 1 000 (700/300) |

Splits are stratified with seed 0 (`data.load_task`). Downloaded files are treated as data only.

## Seeds

All in `code/study.py`: `SEED = 0` (data split, main models), explained instances: `RandomState(SEED + 7)`;
50-row background: `RandomState(SEED + 11)`; model variant `v` (bootstrap refit) uses seed `v` and a bootstrap
resample drawn with `RandomState(1000 + v)`; estimator runs use `default_rng([SEED, data set, model, estimator, instance, budget])` (`stage_est.py`); background draw `k`
(of 20) uses `RandomState(1000 + k)` (`stage_background.py`; first 50 explained instances, 30 on ACS Employment).

## Pipeline and commands (in order)

Intermediate payoff tables (`2^d` floats per instance and variant, about 2 GB in total) are written to `$SHAPREL_WORK`
(default `/hutian/work`) and are **not** shipped; everything downstream of them is in `results/`.
All commands are run from `code/`. Paths come from environment variables with defaults: `SHAPREL_DATA` (downloaded data, `/hutian/data`), `SHAPREL_WORK` (payoff tables and high-dimensional parts, `/hutian/work`) and `SHAPREL_RESULTS` (outputs; default the repository's `results/`, resolved relative to `code/`).

| stage | command | writes | approximate cost (1 CPU) |
|---|---|---|---|
| 1 payoff tables | `bash run_tables_small.sh <pima\|gmsc\|acs>`; `python stage_tables.py <acs_emp\|german> <model> <variant> <chunk> <nchunks>` | `$WORK/tables/` | Pima/GMSC/ACS: minutes per model and variant; ACS Employment: about 4-6 min per model and variant; German Credit: 1.7 h per LR variant (40 instances), 1-2 h per RF chunk of 5 instances (8 chunks per variant, 3 variants) |
| 2a exact values | `python stage_exact.py <ds> <model>` | `results/exact/`, `results/multiplicity/` | seconds-minutes |
| 2b estimator runs | `python stage_est.py <ds> <model> <kernel\|perm\|leverage\|kernel_l1>` (or `bash run_est_ds.sh <ds>`) | `results/per_instance/*.csv.gz`, `results/raw/*.npz` | 1-5 min per cell and estimator, about 10 min for German Credit per model |
| 3 background draws | `python stage_background.py <ds> <model>` (or `bash run_background.sh <ds>`; draws can be split over jobs: `stage_background.py <ds> <model> K0 K1`, then `merge_background.py <ds> <model>`; ACS Employment RF was run that way, 10 jobs of 2 draws) | `results/background/` | about 20 min per ACS Employment cell; small-d tasks about 1 min |
| 4 high-d stage | `bash run_highd.sh <lr\|rf\|xgb\|mlp> I0 I1` per block of explained instances (30 per model; one job per instance was used), then `python merge_highd.py; python analyze_highd.py` | `$WORK/highd_parts/`, `results/highd/*.npz` (all runs; Git LFS), `results/summary/highd.csv`, `highd_instances.csv`, `paper/figures/fig_highd.pdf` | per instance: LR about 4 min, MLP 7-9 min, XGB about 10 min, RF about 36 min (shared host); 12 GB memory per job |
| model quality | `python stage_quality.py` | `results/model_quality.csv` | 2 min |
| library validation | `python validate_estimators.py` | `results/validation.csv` | tens of minutes (the library runs call the real model) |
| analysis | `python analyze_main.py; python analyze_noise.py; python analyze_diag.py; python analyze_highd.py` | `results/summary/*.csv`, `paper/figures/*.pdf` | 25 s, 10 s, 6 s, 1 min |
| tables and numbers | `python make_tables.py` | `paper/tables/*.tex`, `paper/tables/numbers.tex` | seconds |

Total job time as recorded by the compute resource ledger for the whole study: see the end of this file.
The jobs ran in parallel on a shared, heavily loaded host, so wall times per job are inflated by contention.

## Which script produces which table and figure

| item in the paper | script | file |
|---|---|---|
| Fig. 1 (share reliable vs budget) | `analyze_main.py` | `paper/figures/fig_budget.pdf` |
| Table 1 (share reliable at c, c*, c* d / 2^d) | `make_tables.py` (from `reliability.csv`) | `paper/tables/tab_main.tex` |
| Table 2 (reliability by near-tie gap) | `analyze_main.py` -> `make_tables.py` | `tab_gap.tex`, `gapbins.csv` |
| Fig. 2 (run vs retraining vs background noise) | `analyze_noise.py` | `fig_noise.pdf`, `noise_sources.csv` |
| Table 3 (estimators, l1 default) | `make_tables.py` | `tab_est.tex` |
| Fig. 3 (two-run diagnostic) | `analyze_diag.py` | `fig_diag.pdf`, `diagnostic.csv` |
| Fig. 4, Table 4 (d = 262 stage) | `analyze_highd.py` -> `make_tables.py` | `fig_highd.pdf`, `tab_highd.tex`, `highd.csv` |
| Appendix: model quality, validation vs library, sensitivity, noise table, diagnostic table | `make_tables.py` | `tab_quality`, `tab_valid`, `tab_sens`, `tab_noise`, `tab_diag` |
| Appendix figures (granularity, estimators) | `analyze_main.py` | `fig_granularity.pdf`, `fig_estimators.pdf` |
| every number quoted in the text | `make_tables.py` | `paper/tables/numbers.tex` |

## Layout

`code/`: `data.py` (loaders, featurizer), `models.py` (four model classes), `payoff.py` (payoff tables, exact Shapley
values), `estimators.py` (Kernel SHAP, permutation sampling, Leverage SHAP, l1 default), `metrics.py` (reliability
metrics), `study.py` (configuration), `stage_*.py` (pipeline), `analyze_*.py`, `make_tables.py`, `validate_estimators.py`.
`results/`: `exact/` (exact Shapley vectors, all variants), `per_instance/` (per instance and budget: all reliability and
accuracy metrics), `raw/` (all R = 100 raw runs of every instance and budget; Git LFS), `background/`,
`multiplicity/`, `highd/` (all runs of the d = 262 stage; Git LFS), `summary/`, `model_quality.csv`, `validation.csv`. `paper/`: LaTeX sources, bibliography, figures,
generated tables.

## Notes and caveats

* Runs of the stochastic estimators read a precomputed payoff table. The model-call cost per run is identical to a
  real run with the same coalitions (the model is deterministic). The estimators are ports; `validate_estimators.py`
  compares them with `shap.KernelExplainer` / `PermutationExplainer` on 9 cases (paper, the validation appendix). They agree
  closely for Kernel SHAP at budgets of 8d and above; at 4d the table-based Kernel SHAP is less reproducible than the
  library, and the library's `PermutationExplainer` uses a different budget accounting, so permutation results are
  reported for our antithetic estimator only.
* Kernel SHAP and Leverage SHAP enumerate all coalitions once the budget reaches `2^d - 2` and are then exact and
  deterministic; such cells are marked in the tables and excluded from the summary statistics in the text.
* `kernel_l1` is the default call of the installed `shap` release (`l1_reg="num_features(10)"`); it was run on German
  Credit only.

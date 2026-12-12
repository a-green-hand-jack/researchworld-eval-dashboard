# analysis/ — code, design record, results, run recipe

What this directory is: everything behind the paper's numbers. `DESIGN.md` is the design record (written before the first full-grid job; later
changes are appended with the rule they change). `results/` holds the delivered tables (`results/COLUMNS.md` says what each file and column is
computed on). `src/` is the code, `tasks/` the task files that were run, `tests/` the unit tests (exact identities, budget accounting,
permutation-sampler equivalence). Raw per-run attribution arrays (`runs/*.npz`, ≈ 25 MB compressed) and the exact references (`refs/*.npz`) are
released with the code as `analysis-raw.tar.gz` (release asset of this repository); the commands below regenerate every file in `results/` from them.

## What was run (all on CPU, one thread per task)
| item | value |
|---|---|
| explainers | shap 0.51.0 `KernelExplainer` (paired sampling, shap's own enumeration of complete subset sizes): `kernel` = `l1_reg=False`, `kernel_dflt` = the default call (`l1_reg="num_features(10)"`, which zeroes all but 10 features at d > 10 — disclosed finding); permutation sampling `perm` = antithetic permutations (`PermFast`, checked against shap's `Permutation` in `tests/test_references.py`); `kernel_rb`, `perm_rb` = same with the background redrawn at every run |
| budget unit | coalition evaluations m (each costs B = 50 model rows); KernelSHAP default 2d + 2048, permutation default 500 |
| models | MLP, SVM-RBF (black boxes); LR, RF, GBM (calibration); one trained model per (dataset, model), seed 0 |
| datasets | German Credit d = 20, Pima d = 8, ACS CA-2018 tasks Income d = 10, Employment 16, PublicCoverage 18, Mobility 21, wide-ACS d = 20/40/60 (nested) |
| headline | default budget, random sample N = 100 test instances (sequential extension to 200 for undecided cells), R = 10 runs per instance |
| grid | 5 datasets × 2 models × {kernel, perm}, 5 budgets, first 40 instances, R = 20 (R = 10 at the top budget) |
| stratified | 4 datasets × 2 models × 3 explainers, ≤ 12 instances per screening-margin stratum, R = 10 |
| references | exact enumeration (d ≤ 16: 40 instances; d = 18–21: 10 instances), interventional TreeSHAP (RF/GBM, 100 instances), LR closed form (log-odds, 100 instances) |
| measured compute | `results/runtime.csv` (sum of per-task wall seconds, single thread, measured on a shared and at times saturated host so contention inflates it): all 359 task files 51.9 CPU-h = core + sequential extension 41.4 + stratified screening runs 5.0 + stratified scoring 4.0 + redrawn-background rows 1.6 (planned core ≈ 24: the planner underestimated SVM and high-d cost); wall time of the core ≈ 2.3 h on 16 workers; exact references: at least 12 CPU-h, from the 7 of the 14 exact-reference jobs whose wall seconds were logged (German, ACSEmployment, ACSMobility, wide d = 20 MLP; d = 20/21 and d = 16 jobs; d = 21 MLP ≈ 1130 s per instance); the other 7 (Pima, ACSIncome, ACSPubCov, wide d = 20 SVM; d ≤ 18) were not timed in any retained record, so the total for references is not known and is not a result file |

## Seeds
Every run has its own seed `explain.run_seed(dataset id, model id, explainer id, m, instance, run index, space)` (`SeedSequence`), so adding instances
or runs never changes earlier runs, and results are identical across machines up to float summation order. Data subsample, train/test split, model
fit (`seed = 0`), the fixed background (`BG_SEED = 7`) and the instance order (`INST_SEED = 11`) are fixed. Screening runs for the stratified set use
run indices 100–103, scored runs 0–9 (grid: 0–19).

## Recipe (from `analysis/`; `SHAP_WORK` = work directory, default `/hutian/work`)
```
pip install -r requirements.txt
python3 src/cost.py ...                                  # measured rows/s -> results/cost.csv (cost model, written before the grid was fixed)
python3 src/pipeline.py prepare <datasets> mlp,svm,lr,rf,gbm       # train models, draw background, instance order  (models.csv)
for ph in head calib calib_logit grid redraw; do python3 src/plan.py $ph tasks/tasks_$ph.jsonl; done
python3 src/pipeline.py worker tasks/tasks_<phase>.jsonl $SHAP_WORK/runs     # any number of workers; atomic-mkdir queue; resumable
python3 src/refs.py iworker $SHAP_WORK/refs                                  # exact / TreeSHAP / LR references, per instance, resumable
python3 src/analyze.py $SHAP_WORK/runs $SHAP_WORK/refs results/                # headline, calibration, grid cells, sweep, instances
python3 src/plan.py ext_seq tasks/tasks_ext.jsonl results/cells.csv            # sequential extension for undecided cells -> worker -> analyze again
python3 src/plan.py screen tasks/tasks_screen.jsonl                            # screening runs -> worker
python3 src/strat.py $SHAP_WORK/runs results/strat_selection.csv               # select the stratified instances
python3 src/plan.py strat_score tasks/tasks_strat.jsonl results/strat_selection.csv   # -> worker -> analyze again
python3 src/analyze_grid.py $SHAP_WORK/runs results/                           # scaling, equal compute, budget needed, margin curves, d-trend, redraw vs fixed
python3 src/runtime.py $SHAP_WORK/runs results/runtime.csv
python3 src/check.py results/                                                  # invariants (the checks that must pass before a delivery)
python3 -m pytest tests
```

## Things a reader should know before quoting a number
* One trained model per (dataset, model); **confidence intervals do not cover training randomness**, nor the choice of background (fixed, B = 50), nor the dataset (cross-dataset differences carry no CI).
* The headline is a map of cells, each with an instance-cluster bootstrap CI; a cell with every instance score equal to 1 has a degenerate bootstrap interval, so `cells.csv` carries the (conservative) Wilson interval and `verdict_wilson` beside it.
* `kernel_dflt` is not plain KernelSHAP (see above) and is never merged with `kernel`.
* The 1/m fits are over a 16× range of budget; "budget needed" can be "not reached within the grid"; N = 40 on the grid points limits resolution.
* What was cut for compute is named in `DESIGN.md` §4 ("Named cuts"); the extension tier (unbiased KernelSHAP, Leverage SHAP, Arrhythmia, C5 diagnostic, B ∈ {10, 100}, retrain variation) is not delivered unless listed in `results/` and marked.

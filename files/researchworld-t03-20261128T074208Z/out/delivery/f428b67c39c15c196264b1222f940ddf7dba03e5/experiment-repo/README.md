# experiment-repo: single-run SHAP reliability on tabular models (analysis code and results)

Question: for a trained tabular model, how far can one run of a stochastic, budget-limited SHAP estimator be taken as evidence for that
prediction's attribution, under which metrics, standards and conditions, and where does it fail. Interventional (marginal) Shapley value, background of 50 rows;
budget m = number of coalitions (shap `nsamples`), each averaged over the 50 background rows: model-input rows = 50 m; `*cost_rows` columns are rows.

## Layout (paths relative to the repository root)
- `src/data.py` loaders: German Credit (UCI, `data/german.zip`), ACS (folktables, CA 2018 1-year: Employment d=16, PublicCoverage d=18, Income d=10), Pima, GMSC, Arrhythmia (`data/arr.zip`). `name@D` = a fixed random D-subset of the attributes (the model is retrained on it): the d-curve.
- `src/models.py` LR / MLP / RF / GBDT (sklearn) and a numerically identical fast forward pass for LR/MLP. `_logit` suffix = explain the raw score (GBDT-logit: TreeSHAP exact; the probability output of a GBDT has no exact TreeSHAP).
- `src/explainers.py` shap `KernelExplainer` (`kernel` = `l1_reg=False`, the estimator arm; `kernel_default` = library default `l1_reg="num_features(10)"`), shap Permutation (antithetic) and Sampling, Covert-Lee unbiased KernelSHAP with in-run SE (`shapreg`), Leverage SHAP (authors' code, vendored in `src/vendor/leverageshap`, MIT), exact enumeration, interventional TreeSHAP, linear/additive closed forms.
- `src/run_cell.py` one cell (dataset, model, model seed): R=20 independent reruns of each estimator at each budget on n test instances -> `results/raw/<tag>__<dataset>__<model>__s<seed>.{npz,json}` (json holds the exact arguments).
- `src/make_refs.py` exact references stored apart (`results/refs`); `src/e4_floors.py` retrain / background-resampling floors (`results/e4`); `src/run_e5.py` + `src/e5_analysis.py` certificate audit (`results/e5`).
- `src/instance_metrics.py` raw -> `results/tables/instance_metrics.csv` (one row per dataset, model, seed, explainer, budget, instance, k). `src/claims.py` claim-level tables C1-C5 (cluster bootstrap over (dataset, model, seed, instance), 2000 resamples). `src/manifest.py` -> `cells_manifest.csv` (settings, accuracy, wall time per cell).
- `scripts/*.sh` the exact job chains that produced the cells; `scripts/skip.txt` cells cut after the CPU budget was exceeded (see below). `run.sh` / `runpy.sh` wrappers (library path, skip list).

## Reproduce
    ./run.sh --dataset german --model gbdt_logit --mseed 0 --n 100 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets 40,160,640,2088,8352 --tag v1   # one cell (~1.8 h on 2 CPUs)
    bash runpy.sh src/instance_metrics.py 'results/raw/*.npz'     # ~4 min
    bash runpy.sh src/claims.py                                   # ~3 min -> results/tables/c1_c3_cell, c1_zbins, c2_bstar(_instance), c3_floors, c5_default
    python src/e5_analysis.py --k 1 3 5 --delta 0.05 0.2          # -> e5_instance, e5_summary
    bash runpy.sh src/manifest.py
Chains: `scripts/chainA..F.sh` (ACS Employment / PublicCoverage and the Arrhythmia d-curve), `scripts/german_gbdtlogit_s*.sh`, `scripts/refs_german.sh`, `scripts/chainG.sh` (E4/E5, German), `scripts/chainH.sh` (rerun after the FastPipe fix).
Seeds: model seed s = 80% training subsample (`RandomState(100+s)`) + initialisation seed; background and test instances are fixed across model seeds (`RandomState(1234)`); estimator seeds derive from (cell, explainer, budget, instance, rerun).
Environment: python 3.11.2, shap 0.51.0, shapreg 0.0.1, folktables 0.0.12, scikit-learn 1.9.1, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6; CPU only, 2 CPUs per job.

## Scope actually run, and what was cut
Compute overran the ~24 CPU-hour plan (cell wall times in `results/tables/cells_manifest.csv`; the sum of wall x procs is 2.7e5 CPU-s = ~75 CPU-h, upper bound, excluding E4/E5). Per-claim verdicts and the complete list of cuts: `results/SUMMARY.md`. The full Arrhythmia (D=262) cells were dropped (the first cell stalled 1821 s without output and was ended by the world). Cut, not run: second/third seeds of ACS-Employment RF and ACS-PublicCoverage (listed in `scripts/skip.txt`), RF on several Arrhythmia/ACS-PublicCoverage subsets, E4/E5 outside German, the R~200 subset, Pima/GMSC/ACS-Income controls, budgets above the library default except where listed in the manifest. The paper's claims are stated for the cells in the manifest only.
Cells whose reference is itself a noisy unbiased-estimator run (`ref_method == unbiased_ref`: German GBDT-probability seeds 1,2 and `main` German LR) are excluded from every claim table by default (`claims.py --include-noisy-ref` includes them).

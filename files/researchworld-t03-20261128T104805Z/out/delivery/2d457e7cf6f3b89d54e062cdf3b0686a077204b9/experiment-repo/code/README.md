# Code: reproduction notes

Single-run SHAP reliability study (experiment-repo). Everything here runs from `code/`; outputs go to `../results/`.

## Environment

- Python 3.11.2; numpy 2.4.6, pandas 3.0.6, scikit-learn 1.9.1, shap 0.51.0 (pinned: its KernelExplainer defaults are a finding),
  folktables 0.0.12, leverageshap (Musco & Witter, authors' release), shapreg (Covert & Lee, authors' source archive; not on PyPI).
- Data under `/hutian/data` (override with `SHAP_DATA_DIR`): `german.data` (UCI Statlog German Credit);
  `folktables/2018/1-Year/psam_p06.csv` (ACS 2018 1-year, California person file); `arrhythmia/arrhythmia.data` (UCI Arrhythmia).
- Sandbox: 2 CPUs, 4 GB per job. Measured predict cost ≈ 1.3–1.8 µs per row for the sklearn models used.

## Files

| file | role |
|---|---|
| `common.py` | datasets (German d = 20; ACSIncome d = 10; ACSEmployment d = 16; Arrhythmia, nested d-subsets by `ARR_PERM`; `german_planted`, the semi-synthetic stress bed: German features with a planted label, `planted_label`), models (LR and MLP pipelines, GBDT), background (m = `N_BACKGROUND` = 50), log-odds and probability output |
| `oracle.py` | value table over all 2^d coalitions for d ≤ `ENUM_MAX_D`; `RowOracle` (explainers run unchanged on table lookups, rows counted); exact Shapley by enumeration |
| `targets.py` | exact targets: enumeration (value table or chunked), LR closed form in log-odds, interventional TreeSHAP in raw (log-odds) output |
| `estimators.py` | arms as published: shap KernelExplainer (`l1_reg=0` and shipped default), PermutationExplainer, Covert & Lee paired and unbiased (shapreg), Leverage SHAP (background-averaged game, declared), converged paired Covert & Lee (reference only) |
| `reference.py` | converged reference for MLP at d > 16; validated on the first N instances against chunked enumeration (`--validate`) |
| `run_cell.py` | one (dataset, model, seed, d, output) cell: each arm at budgets 512, 1024, 2048, 4096 coalitions, 20 reruns per instance, plus shap's default; `--depth` sets the GBDT depth (interaction dial); for GBDT the instances on which TreeSHAP fails its additivity check are skipped and listed in the meta (`skipped_additivity`), and the next instances of the draw take their place; `--m` sets the background size (default `N_BACKGROUND` = 50; other sizes draw their own rows and leave the instances unchanged); `--instances` runs a subset of the draw (the R = 200 subset); saves `results/cell_*.npz` and a `.json` sidecar |
| `kappa.py` | interaction content κ(x) per instance: relative residual of the best additive least-squares fit to the value function over 1024 uniformly drawn coalitions (seeded per instance); 0 for an additive game |
| `kappa_cells.py` | κ(x) for finished cells: refits each cell's model from its metadata, checks it reproduces the cell's `fx`, writes `results/tables/kappa_cells.csv` |
| `price.py` | C4b, price of certification: rows an SE-certified unbiased run needs (certified share ≥ 1/2) against rows an efficient arm needs to be right (share ≥ 1 − δ), per instance, at equal rows; censored where not reached; `results/tables/price_cells.csv` |
| `halves.py` | split-half certificate on the efficient arms: kernel_wls (paired Shapley-kernel sample) and permutation (antithetic pairs) re-implemented on the value game with their coalitions exposed; each run split into two halves at B/2; certified when the halves agree on the top-k set; `results/tables/halves_*.csv` |
| `certify.py` | in-run certificates on the covert_unbiased arm, calibrated on the reruns: SE with Bonferroni over pairs, uncorrected plug-in, SHAP@k overlap rule (eps = 0 and eps = 0.1·\|φ\|_(k)), Goldwasser & Hooker set and order tests (authors' code, see Reproduce), split-half, and adaptive budget doubling for each rule; `results/tables/certify_<cell>.csv` |
| `active.py` | active-feature count of each cell's model (GBDT: features with positive importance; LR: nonzero coefficients) and the nonzero attributions of the exact target per instance (min, median, max): what the default's 10-attribution truncation has to keep; `results/tables/active_features.csv` |
| `default_l1off.py` | C5, equal rows: shap's default with `l1_reg = 0` on the same coalitions and rows as the default (`nsamples="auto"`, the same seeds), per cell; its rows are checked against the cell's `rows_default`; writes `results/l1off/<cell>.npz`, which `analyze.py` reads as the arm `kernel_default_l1off` (budget `default`) |
| `cells.py` | Tab 1: one row per cell with the data split sizes, the refit model's test and train accuracy and AUC, class balance, budgets, background m, target method, and an `fx_match` check of the refit model against the cell's stored outputs; `results/tables/cells.csv` |
| `halves_calibration.py` | calibration of the split-half rule from `halves.py` output: certified share and P(top-k correct \| certified) per arm, budget and k, with cluster-bootstrap intervals over instances; `results/tables/halves_calibration.csv` |
| `checks.py` | one-off checks: TreeSHAP log-odds vs probability, Covert & Lee paired vs unbiased; output in `results/checks/checks.txt` |
| `analyze.py` | per-run metrics (top-k set, sign, adverse-direction and ε-tolerant top-k; rerun-pair repeatability; reliable-instance fraction (top-k rerun agreement ≥ τ, τ = 0.8, 0.9 primary, 1.0); Nogueira stability; RBO, relative L2, plug-in z, SE coverage, other-instance null; global-importance control) with cluster-bootstrap intervals over instances |
| `jobs.sh` | one grid cell as a job: `bash code/jobs.sh DATASET MODEL [SEED] [OUTPUT]` |
| `floors.py` | noise floors on German GBDT: retraining (model seeds, equal-accuracy filter) and background resampling; target and covert_unbiased reruns at 2048 coalitions; `results/floors/` |
| `floors_analyze.py` | read-out of the floors: how often the top-k set of the target moves with the model seed or the background (against the cell's target and against its own), and the rerun error; `results/tables/floors_german_GBDT.csv` |
| `c1b.py` | C1b: plug-in z against the baselines (AUC, paired differences, z bins) over the finished cells; `results/tables/c1b.csv` |
| `c2.py` | C2: required budget against sigma^2 / gap^2 on the R = 200 subset (covert_unbiased), with the gap and sigma^2 factors alone; instances not reached within 4096 coalitions are censored (coded 8192, a rank above the grid); `results/tables/c2.csv` |
| `r200.py` | R = 200 check of the per-instance read-out: the three efficient arms on the same instances as the R = 20 cells (German GBDT subset, stress bed); reruns 0..19 must reproduce the R = 20 cell exactly; reports reliable fraction, top-k accuracy and rel. L2 at R = 20 and R = 200, and the instances whose reliable class changes; `results/tables/r200_reliability.csv`, `r200_class_flips.csv` |
| `sweep_m.py` | background-size sweep (German GBDT seed 0, first 30 instances, budgets 512 and 4096, three efficient arms, m = 10, 25, 50, 100): accuracy against each m's own target and against the m = 50 target, and how far the target moves with m; `results/tables/sweep_m.csv` |

## Reproduce

```
# German Credit d = 20 (MLP first builds its converged reference, validated on 20 instances)
bash code/jobs.sh german GBDT 0
bash code/jobs.sh german LR 0
bash code/jobs.sh german MLP 0
# ACSEmployment d = 16 (exact enumeration for every model)
bash code/jobs.sh acs_employment GBDT 0
bash code/jobs.sh acs_employment LR 0
bash code/jobs.sh acs_employment MLP 0
# ACSIncome d = 10, probability output (secondary arm, exact enumeration)
bash code/jobs.sh acs GBDT 0 prob
bash code/jobs.sh acs MLP 0 prob
# Arrhythmia d-curve (one d per job; LR and GBDT, n = 20, default plus 1024 and 2048 coalitions)
#   EXTRA="--n_inst 20 --d 40 --budgets 1024 2048" TAG=_d40 bash code/jobs.sh arrhythmia LR 0
# interaction dial (German GBDT, n = 30, budgets 512 and 4096, four arms and default); depth 3 is the seed-0 cell's first 30 instances
#   EXTRA="--depth 1 --n_inst 30 --budgets 512 4096" TAG=_depth1 bash code/jobs.sh german GBDT 0
#   EXTRA="--depth 6 --n_inst 30 --budgets 512 4096" TAG=_depth6 bash code/jobs.sh german GBDT 0
# R = 200 subset (30 German GBDT instances chosen by position from results/subset_german_GBDT_s0.json, four budgets);
# reruns 0..19 reproduce the R = 20 cell exactly (r200.py checks it). covert_unbiased first, then the three efficient arms
POS=$(python3 -c "import json; print(' '.join(map(str, json.load(open('../results/subset_german_GBDT_s0.json'))['positions'])))")
#   EXTRA="--reruns 200 --instances $POS --arms covert_unbiased --skip_default --out ../results/cell_german_GBDT_s0_logodds_r200.npz" TAG=_r200 bash code/jobs.sh german GBDT 0
for ARM in kernel_wls permutation covert_paired; do
  EXTRA="--reruns 200 --instances $POS --arms $ARM --skip_default --out ../results/cell_german_GBDT_s0_logodds_r200_$ARM.npz" TAG=_r200_$ARM bash code/jobs.sh german GBDT 0
done
# R = 200 on the stress bed (its 30 instances, budgets 512 and 4096, the three efficient arms)
for ARM in kernel_wls permutation covert_paired; do
  EXTRA="--reruns 200 --n_inst 30 --budgets 512 4096 --arms $ARM --skip_default --out ../results/cell_german_planted_GBDT_s0_logodds_r200_$ARM.npz" TAG=_r200_$ARM bash code/jobs.sh german_planted GBDT 0
done
python code/r200.py
# background-size sweep (German GBDT seed 0, first 30 instances, budgets 512 and 4096, three efficient arms); m = 50 is the cell above
for M in 10 25 100; do
  EXTRA="--m $M --n_inst 30 --budgets 512 4096 --arms kernel_wls permutation covert_paired --skip_default --out ../results/sweep/german_GBDT_s0_logodds_m$M.npz" TAG=_m$M bash code/jobs.sh german GBDT 0
done
python code/sweep_m.py
# opt-in arms, not in the default arm list: SamplingExplainer (samples = M / 2d) and Leverage SHAP
#   EXTRA="--arms sampling leverage_shap --skip_default --out ../results/cell_german_GBDT_s0_logodds_arms2.npz" TAG=_arms2 bash code/jobs.sh german GBDT 0
# noise floors (German GBDT, 30 instances): model seeds 0-29 and 10 background draws, then their read-out
python code/floors.py retrain --seeds $(seq 0 29) --instances 1 6 10 15 18 20 34 36 41 44 46 50 53 55 57 58 63 64 69 70 71 72 73 77 80 83 84 85 87 97
python code/floors.py background --draws 10 --instances 1 6 10 15 18 20 34 36 41 44 46 50 53 55 57 58 63 64 69 70 71 72 73 77 80 83 84 85 87 97
python code/floors_analyze.py results/floors results/cell_german_GBDT_s0_logodds.npz --out results/tables/floors_german_GBDT.csv
# stress bed (semi-synthetic, synthetic label on German features: additive part plus a planted three-way product; GBDT depth 3,
# n = 30, budgets 512 and 4096, four arms and default); supports the boundary statement only
EXTRA="--n_inst 30 --budgets 512 4096" bash code/jobs.sh german_planted GBDT 0
# split-half calibration and the active-feature count (d-curve and German cells)
# split-half on the efficient arms, one table per cell (the German cell on its 30-instance subset)
python code/halves.py --cell ../results/cell_acs_employment_MLP_s0_logodds.npz --out ../results/tables/halves_acs_employment_MLP_s0.csv
python code/halves_calibration.py ../results/tables/halves_*.csv --out ../results/tables/halves_calibration.csv
# C1b: plug-in z against the baselines (AUC, paired differences, z bins) over the finished cells
python code/c1b.py ../results/cell_*.npz --out ../results/tables/c1b.csv
# C2: required budget against sigma^2 / gap^2, with the gap and sigma^2 factors alone (R = 200 subset)
python code/c2.py ../results/cell_german_GBDT_s0_logodds_r200.npz --out ../results/tables/c2.csv
python code/active.py ../results/cell_arrhythmia_d*_s0_logodds.npz ../results/cell_german_GBDT_s0_logodds.npz --out ../results/tables/active_features.csv
# C5: shap's default at l1_reg = 0 on the default's own coalitions and rows (per cell with the default; writes results/l1off/)
python code/default_l1off.py results/cell_arrhythmia_d40_GBDT_s0_logodds.npz   # likewise for the other cells named in the metrics
# metrics (reads results/l1off/ where present)
python code/analyze.py results/cell_*.npz --out results/tables/metrics.csv
# Tab 1: model quality and run settings per cell
python code/cells.py results/cell_*.npz --out results/tables/cells.csv
# interaction content and the price of certification (both on the finished cells)
python code/kappa_cells.py results/cell_*.npz --out results/tables/kappa_cells.csv
python code/price.py results/cell_*.npz --k 1 3 5 --out results/tables/price_cells.csv
python code/halves.py --cell results/cell_german_GBDT_s0_logodds.npz --subset results/subset_german_GBDT_s0.json --arms kernel_wls --out results/tables/halves_german_GBDT_s0_kernel_wls.csv
# certificates; the Goldwasser & Hooker tests are the authors' helper.py, loaded by path from a checkout:
#   git clone https://github.com/jeremy-goldwasser/feature-rankings && git -C feature-rankings checkout d87e3c7
#   (the checkout has no licence file, so it is not vendored here)
FEATURE_RANKINGS_HELPER=/path/to/feature-rankings/HelperFiles/helper.py \
  python code/certify.py results/cell_*.npz --out results/tables/certificates.csv
```

Each cell uses 100 instances (`--n_inst 100`), 20 reruns (`--reruns 20`), seed 0 for the model, and derives every explainer seed from
(dataset, model, seed, d, instance, arm, budget, rerun) by SHA-256, so reruns are independent and repeatable.

## Results files, regeneration and runtimes

- The raw runs are `results/*.npz` (the cells, their `_r200`, `_ext`, `_arms2` and `_depth` variants, the references), `results/l1off/`, `results/sweep/` and `results/floors/`: 54 `.npz` files, about 98 MB, tracked in experiment-repo's `main`. Not in paper-repo, which carries the text outputs: `results/tables/*.csv` (including `r200_reliability.csv`, `r200_class_flips.csv` and `sweep_m.csv`), `results/checks/checks.txt`, the `cell_*.json` sidecars and `results/subset_german_GBDT_s0.json`. Each run's `.npz` regenerates from the commands above, with the same numbers because every seed is derived from the cell's settings.
- Each `.json` sidecar records its cell's settings and `seconds`, the run's wall-clock time (one job, one process; on the shared 2-CPU sandbox it includes host load). Cell runs range from about 2 min (Arrhythmia d = 8, GBDT) to 6.9 h (German MLP, `seconds` 24,733) and 6.1 h (German LR). The six R = 200 runs of the efficient arms took 52 to 64 min each on the German GBDT subset (3,117 to 3,862 s) and 34 to 42 min on the stress bed (2,041 to 2,509 s); the unbiased arm's R = 200 run on the German subset, which C2 uses, took 5,903 s. The sweep runs took 352 s (m = 10), 537 s (m = 25) and 1,161 s (m = 100). The 37 cell sidecars (30 cells, the unbiased R = 200 run and the six R = 200 runs of the efficient arms) sum to 155,871 s, 43.3 h; without the six runs of the efficient arms they sum to 138,886 s, 38.6 h, the figure the paper gives for its cell runs.
- Whole study: the local-compute ledger records 174,916 CPU-seconds (about 48.6 CPU-hours) for all of the study's jobs, including the cell runs, the sweep, the R = 200 runs, the floors, the certificates and split-half, and the table jobs. It also charges runs that were later superseded or extended, which it does not separate. Each job was one process that held 2 CPUs of the host (observed at 1.0 to 1.4 CPUs in use), and two or three containers shared each physical CPU, so the sidecar times are wall-clock and include host load; the ledger figure is the CPU time the jobs were charged.

## Targets and what is exact

- d ≤ 16: target is full enumeration of 2^d coalitions on the m background rows (log-odds). Every model call in the arms is a table lookup, so the arms' own randomness is unchanged and the rows requested are counted.
- LR, any d: closed form in log-odds (`targets.lr_closed_form`); checked against enumeration to 1e-16 on German instance 0 (d = 20).
- GBDT, any d: interventional TreeSHAP with `model_output="raw"`; checked against enumeration to 1.2e-8 on German instance 0.
- MLP at d = 20: converged paired Covert & Lee reference (`reference.py`, threshold 0.002, cap 200k coalitions), two independent runs; their difference and the validation error against enumeration are in `results/reference_*_validation.npz`.
- Probability output is enumerated only (d ≤ 16). TreeSHAP in probability space is not exact (max error 0.004–0.025 in `results/checks/checks.txt`), so it is not used as a target.

## Budget labels and rows

The budget label is the number of coalitions M handed to each arm. The model rows an arm actually requests differ by arm at the same label: on German GBDT seed 0 kernel_wls, paired and unbiased request 50·M rows, but PermutationExplainer requests about 0.56 of that (14,412 rows at label 512, against 25,651). Cross-arm comparisons at "equal budget" are therefore compared on rows (`rows` in each cell), not on the label. Earlier per-label numbers for permutation in the issue thread were at unequal cost.

## Shipped-default facts (shap 0.51.0)

- `nsamples="auto"` → 2M + 2048 coalitions, capped at 2^d − 2, where M is the number of features that vary over the background for the instance (M = d on most instances; on Arrhythmia d = 279 instance 0, M = 209, and the default's 123,351 rows are 2,466 coalitions × 50 + 51 for f(x) and the background mean). The equal-rows arm in `default_l1off.py` uses `"auto"` too, so its rows match by construction (checked per cell).
- `l1_reg="num_features(10)"` is applied unless every coalition is enumerated. Exact only for d ≤ 10 (verified); at d = 11, 12, 16 the default returns 10 non-zero attributions (verified on a synthetic game, max diff 0.127 at d = 11). Efficiency holds in all cases.

## Not finished (as of this commit)

- Grid cells for seeds 1–2 (dropped at the current rates). The interaction dial (German GBDT depth 1 and 6, n = 30) and the Arrhythmia GBDT d = 20 and d = 279 cells are done; d = 279 skips instance 43 on the TreeSHAP additivity check, and the next draw instance takes its place. The 4096-coalition extensions of the efficient arms on Arrhythmia GBDT d = 100 and d = 279 (`*_ext4096.npz`, same 20 instances) test whether the top-3 tail shrinks with budget.
- Split-half on the efficient arms is implemented in `halves.py` for kernel_wls and permutation, as re-implementations on the value game (shap does not expose its coalitions); covert_paired has no split. `certify.py`'s split-half pools two runs at half budget and stays as the between-run rule for covert_unbiased.
- Certificates in `certify.py`: SE with Bonferroni over pairs (the max-t correction is not implemented, Bonferroni is the wider bound), uncorrected plug-in, SHAP@k overlap rule, Goldwasser & Hooker set and order tests, split-half and adaptive doubling. Run on the German GBDT seed-0 cell; the other cells follow. The R ≈ 200 subset and the retrain and background floors (`floors.py`) run on the same 30 instances, chosen from the German GBDT target (`results/subset_german_GBDT_s0.json`).
- shapreg's paired estimator returns no standard error (NaN in the cells); only the unbiased Covert & Lee arm has its own SE, and the certificates use only that arm.
- SHAP@k (Kariyappa et al. 2024): reimplemented from the reading notes in idea-repo (`positioning/reading_notes.md`) with the run's own SEs; no code release confirmed. It is a reimplementation of the stopping rule, not of their sampler: the greedy h/l sampling is replaced by budget doubling.
- Goldwasser & Hooker: Procedures 1 and 2 are the authors' `helper.py` (commit d87e3c7); applied per run with the run's own SEs at alpha = 0.05. The authors' `test_for_max` returns "reject" when its p-value is NaN (0/0); this is kept as published, and the count of such cases is to be reported.
- Rerun-pair repeatability, separate from accuracy, is in `analyze.py` (`*_pair_agree`); the global-importance control and the adverse-direction read-outs are too.
- Results and tables are written under `results/` by the runs above; `results/logs/` keeps the per-cell logs.
- Budget extensions to 16384 coalitions (C4b) are in `cell_german_GBDT_s0_logodds_ext.npz` and `cell_acs_employment_GBDT_s0_logodds_ext.npz` (30 instances, four arms, default skipped); the 4096-coalition Arrhythmia d = 100 and d = 279 extensions are `*_ext4096.npz` (20 instances, three efficient arms). Their tables are in `price_ext.csv` and `metrics.csv`.

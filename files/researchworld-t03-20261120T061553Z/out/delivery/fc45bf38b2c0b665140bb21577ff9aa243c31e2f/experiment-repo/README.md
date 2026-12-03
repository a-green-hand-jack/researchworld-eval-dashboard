# Analysis code for "Is one SHAP run enough?"

Audit of when a single run of a stochastic, budget-limited SHAP estimator gives reliable evidence for a tabular model's prediction.
`docs/PROTOCOL.md` fixes the design and the verdict rules (written before any result; amendments listed at its end), `results/README.md`
gives the schema of every result file, `results/STATUS.md` says what has run and what has not.

## Layout
- `shapaudit/` library: `data.py` (German Credit and Arrhythmia from the UCI archive zips, ACS-Employment via folktables), `models.py` (LR, MLP, LightGBM),
  `cells.py` (exact interventional value tables, live value function for d above the table range, instance/background selection),
  `estimators.py` (re-implementation of shap 0.51.0 KernelSHAP incl. its l1-regularised default, l1-off KernelSHAP, PermutationExplainer, Covert–Lee
  KernelSHAP with standard error, Leverage SHAP Algorithm 1, exact Shapley from the table), `certs.py` (E5 certificate rules),
  `runs.py` (run grid), `metrics.py` (top-k read-outs), `yardstick.py` (E4 retrain/background variants).
- `scripts/` one script per stage (below). `results/` small machine-readable results. `docs/PROTOCOL.md`.
- Bulk arrays (value tables, raw run arrays; about 4 GB for the Tier-1 cells) are not delivered: they live in `$WORK/cells/<cell>` (`/hutian/work` here) and are recomputed by the commands below.

## Environment
Python 3.11, `pip install -r requirements.txt` (numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, lightgbm 4.7.0, torch 2.14.1 CPU, shap 0.51.0, folktables 0.0.12).
Everything runs on CPU. Run with `PYTHONPATH=.` from the repository root. Data are downloaded on first use into `data/raw` (not delivered).

## Data and versions
| dataset | source (as fetched by `shapaudit/data.py`) | version / selection | fetched |
|---|---|---|---|
| German Credit (Statlog) | `https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip`, file `german.data` (UCI id 144) | as published, 1000 rows, d = 20 attributes | 2026-11-18 |
| Arrhythmia | `https://archive.ics.uci.edu/static/public/5/arrhythmia.zip`, file `arrhythmia.data` (UCI id 5) | as published, `?` read as missing; 279 attributes, 262 after constant columns are dropped | 2026-11-18 |
| ACS Employment | folktables 0.0.12 `ACSDataSource`, survey year 2018, horizon 1-Year, survey person, state AL, task `ACSEmployment` | 16 features | 2026-11-18 |

The UCI archive and the Census server serve the current file, not a pinned version; the dataset ids and the date above identify what was used.
Determinism: every random draw is seeded from crc32 of (cell, instance, arm, budget, rerun); model seeds are 0, 1, 2. A cell id is `<dataset>_d<sub|full>_<model>[_logit]_s<seed>`.

## Pipeline (commands)
1. Tables (exact value tables, φ\*, trained model; n = 100 test instances, background m = 30):
   `scripts/build_many.sh DATASET MODEL [D_SUB|full] [prob|logit]` (seeds 0–2) or `scripts/build_cell.py --dataset D --model M --seed S [--d_sub K] [--output prob|logit]`.
   Datasets `german` (d = 20), `ACSEmployment` (d = 16), models `lr|mlp|gbdt`.
   Live cells (d above the table range; GBDT on the raw margin, φ\* from interventional TreeSHAP): `scripts/build_live.py --dataset arrhythmia --d_sub {40,100,279} --model gbdt --seed 0 --n_inst 30`.
2. E1–E3 run grid (R = 20 reruns, all arms × budgets ×{¼,½,1,2,4,16} of 2d+2048 coalitions): `scripts/run_many.sh est CELL`, then `scripts/summarize_cell.py --cell CELL --tag R20`.
   R ≈ 200 subset (30 stratified instances, ×{¼,1,4}): `scripts/select_r200.py CELL` gives the instances; `scripts/run_estimators.py --cell CELL --R 200 --tag R200 --inst LIST --mults 0.25,1,4`; `scripts/summarize_r200.py --cells ...`.
3. E5 certificates (7-stage nested Covert–Lee stream, rules naive/bonf/maxt/split/shapk, R = 20 fresh reruns): `scripts/run_many.sh certs CELL`, `scripts/summarize_certs.py --cells ...` (writes pooled `certificate_coverage.csv`; run over all cells at once), `scripts/compare_cost.py` (price of calibration), `scripts/oracle_tightness.py --cells ...` (certified share vs the oracle “certify iff r_k(x;B) ≥ 1−δ”, R ≈ 200 subset).
4. Pooled analysis C1–C5 (cluster bootstrap over seeds then instances): `scripts/analyze_pooled.py --tag R20 --out results --nboot 500`.
5. E4 yardstick: `scripts/run_yardstick.py --dataset D --model M --seed 0` then `scripts/summarize_yard.py --cells ...`.
6. d-curve: `scripts/dcurve.sh DATASET DSUB OUTPUT MODEL...`; Tier 2 Leverage SHAP: `scripts/run_tier2_leverage.sh`; E7 controls: `scripts/e7_controls.py --cells ...`.
7. E0 fidelity of the re-implementation against live shap 0.51.0: `scripts/e0_fidelity.py` (`results/e0_fidelity_*.json`).
   E0b: the same comparison on the six seed-0 main cells with 100 instances × R=20 (`scripts/e0_library_cells.py`, `scripts/summarize_e0_library.py`, `results/e0_library_*`).

## Figure/table → data
`figtab/provenance.md` (in the delivered paper repository) maps each figure and table to its script and result file. Figures and tables are built by `figtab/` from `results/` only: `verdicts_R20.csv` (Table 1, Fig 1–3), `certificate_coverage.csv`, `fixed_budget_pooled.csv`, `cost_at_equal_reliability.csv` (Table 2, Fig 4),
`oracle_tightness.csv`, `r200_subset.csv`, `yardstick_summary.csv`, `bias_variance_R20.csv`, `instances_R20.csv`, `e7_controls.csv`, `dcurve_summary.csv`, `c5_split_R20.csv`, `e0_library_summary.csv`.
Tier 2 and S4: `verdicts_T2.csv` and `leverage_budget_R20.csv` (`scripts/analyze_pooled.py --tag T2`, `scripts/leverage_summary.py`), `s4_budget_split_R20.csv` (`scripts/s4_budget_split.py`, one run at B against the mean of four runs at B/4, from the raw R=20 arrays).

## Cost (expected run times)
Measured on the shared `local-compute` host (2 CPUs per job, load average about 40 during most runs, so wall-clock is an upper bound); `table_seconds_mean` in each `meta.json` is per instance; the E5, Tier 2 and yardstick times are read from file timestamps and the estimator times from the `sec` column of the tidy files.
| stage | German d=20 | ACS d=16 |
|---|---|---|
| tables, 100 instances (exact value tables and φ\*) | LR 0.5 min, MLP 32 min, GBDT 2.1 h | LR 2 s, MLP 2 min, GBDT 9 min |
| R=20 grid, all arms × 6 budgets + perm500, 100 instances (summed estimator time per cell) | 1–4 min | 1–4 min |
| E5 certificates, per cell (from file times; upper bound under load) | about 10–30 min | about 10–30 min |
| Tier 2 Leverage SHAP, R=20, per cell (from file times; upper bound under load) | up to about 2 h | up to about 2 h |
| E4 yardstick (30 instances × 32 table rebuilds) | LR 10 min, MLP about 8 h, GBDT about 16 h wall (four parallel jobs) | LR 1 min, MLP 30 min, GBDT 1.4 h |
| E0b (live `shap.KernelExplainer`, 100 instances × R=20 × 2 arms) | 0.05–0.2 h per cell | 0.1–0.2 h per cell |
| S4 split (`s4_budget_split.py`) | about 1 min for all 18 cells | |
Live Arrhythmia GBDT cells (margin scale, 20 instances, R=20, all arms and budgets; φ\* by TreeSHAP in about 1 ms): estimator time 18 min (d=40), 25 min (d=100), 65 min (d=262). The pooled analysis (`analyze_pooled.py`, 500 bootstrap replicates) takes a few minutes. The bulk arrays total about 4 GB for the Tier-1 cells. The German GBDT tables and the German MLP/GBDT yardstick dominate the total.

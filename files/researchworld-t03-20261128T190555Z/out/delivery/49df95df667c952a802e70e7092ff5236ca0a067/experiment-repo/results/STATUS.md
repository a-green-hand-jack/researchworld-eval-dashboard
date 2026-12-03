# STATUS (unfinished work, failures, compute) — rewritten at each delivery

Written at the first delivery; the last section lists what was still running.

## Not run (planned in the Outline / commitment, dropped) — see `results/summary/grid.csv` rows with status `not_run`
- GMSC (Tier 2); Arrhythmia MLP; extra model seeds (s1,s2) for the d=18 ACS-public cells, for RF and for LR (LR is convex: seeds identical up to solver tolerance); German d-curve LR cells (the German d∈{8,12,16,20} curve exists for XGBoost and MLP; the d=12 XGBoost cell was lost when a job was interrupted, relaunched, and now exists); shap `SamplingExplainer` arm; FT-Transformer/ResNet; background-size sweep (|B|=50 everywhere).
- The high-budget (4× the shipped default, not the 16× of the plan) level exists only for the German d=20 cells (30 instances, R=10, arms covK/shapK/shapKdef/…, `_hi` cells).

## Known problems with what was run
- `german_mlp_s1` has test AUC 0.545 (the seed failed to train); its attributions explain a near-constant model. It is kept in `grid.csv` and flagged by `test_auc`, and excluded from the pooled rows (see below).
- The model called "gbdt" everywhere is XGBoost (150 trees, depth 4), not scikit-learn HistGB.
- shap's interventional TreeSHAP for XGBoost explains the margin, not the probability game audited here: those cells use enumeration (d≤18) or converged permutation references (d=20, 262). Random-forest cells use TreeSHAP (exact for the probability output).
- Arrhythmia has d=262 after dropping constant columns (n=30 instances, R=10); ACS public coverage has d=18. Arrhythmia is the only dataset above d=20: the Arrhythmia d-curve (d=40, 100, 262; below) is the only evidence on d>20, and `arrhythmia@d` cells are nested random column subsets of the 262, each with its own fitted model (so the instances' top-3 margins differ between d as well as the dimension).
- `secs` is wall-clock on a host loaded by many jobs (load ≈ 40–50 on 40 CPUs): report `evals`, not `secs`.
- Converged references (LR/MLP d≥16, XGBoost d=20/262) carry reference noise (median SE ≈ 1e-4, `grid.csv`); E4 floors at d=20 use the same kind of reference, which makes d_bg/d_re conservative.
- E3's predicted B* from z_true uses the same reruns as the empirical B* (partly circular); most instances are censored at the smallest grid budget.
- E5 (certificate calibration, 60 instances, R=10) covers German XGBoost/LR/MLP (d=20), ACS-public XGBoost (d=18) and German d=16 XGBoost; Arrhythmia XGBoost and LR at d=262, and at the d-curve subsets d=40 and d=100, with 30 instances, R=10 each (wide CIs; converged references carry noise). Low-budget look grids (`_lo`: 1/32×–1/2× of the shipped budget, where the unconditional accuracy is 0.80–0.91) exist for German XGBoost and MLP, ACS-public XGBoost and German d=16 XGBoost. No E5 for RF, LR at d=16/18, German d=12.
- The R≈100–200 subset is small (20 instances per cell, stratified on φ*'s relative top-3 gap) and covers German XGBoost (R=200) and ACS-public XGBoost (R=100) only; no MLP cell. Deconvolution of the R=20 rates (`reliable_share.csv`) was validated on these 20-instance subsets only (`reliable_share_validation.csv`): it did not reduce the bias of thresholding (naive bias +0.01–0.07 at δ=0.05, deconvolved +0.01–0.07, larger RMSE), so both are given.

## Arrhythmia d-curve (review finding M3, experiment-repo#9) — run
`arrhythmia@40` and `arrhythmia@100` (nested random column subsets of the 262 attributes, `data.load`, seed 0), XGBoost and LR, n=30 instances, R=10, arms covK/shapK/shapKdef/shapP at 1/16×, 1/4× and 1× of m_default (=min(2d+2048, 2^d−2): 2128 at d=40, 2248 at d=100, 2572 at d=262; no 4× level), converged references (2×1500 antithetic permutations, median SE 1.2e-5–3.0e-5; the d=262 references are noisier for LR, median SE 1.3e-4, see `grid.csv`), E5 streams on all four cells (`--ref_n_inst 30`). Test AUC 0.78/0.80 (d=40 XGBoost/LR), 0.79/0.78 (d=100). `results/summary/dcurve.csv` (`analysis/dcurve.py`) gives the share of instances with reliable top-3 (r_exact ≥ 0.95) per arm and budget, plus `shipped` and `best_common` rows. Limits: the German d-curve (d=8, 12, 16, 20; n=100, R=20) and the Arrhythmia d-curve differ in dataset, n and R; the German curve has no LR cells below d=20; `best_common` is the arm with the highest point share among covK/shapK/shapP, so its share is optimistic by the selection; n=30 gives intervals about ±0.15–0.17 wide. The lev/unb arms were not run on Arrhythmia.

## Compute
Nominal plan 24 CPU-h; the grid, references, floors, E5 and the R200 subset together exceed it (several reference and floor jobs and the E5 streams were added after the plan). The overrun is disclosed here; jobs were run at 2 CPUs each on a host shared with other worlds, so CPU-time figures from wall-clock are unreliable.

## Noise floors (E4/C3) — completed
Background and retrain floors exist for every dataset/model pair run at d≤16 (ACS d=10, Pima d=8, German d=8, 12, 16: XGBoost, MLP, LR) and for German d=20 XGBoost (n=40, R_bg=20), LR and MLP (n=30, R_bg=10); d=20 references are converged (2×1500 permutations), d≤16 exact. German d=16 MLP: only 2 of 10 retrained models fall inside the ±0.01 test-AUC filter (<3), so no retrain floor is reported for it. German 8/12/16 LR cells have no estimator grid cell (not run), so their floors are reported as `explainer=none` rows (background vs retrain only, no rerun disagreement). Rerun disagreement for the German d=20 cells is taken from the grid cells (n=100 → the first 30/40 instances).

## Pooling over model seeds
`german_mlp_s1` (test AUC 0.545) is excluded by rule (`analyze.failed_fits`, AUC more than 0.10 below the other seeds' median) from `pooled_cis.csv` and `c1_auc.csv`; the German MLP pooled rows are seeds 0 and 2 only (140 instances, instance-clustered). It stays in `cells_cis.csv`, `grid.csv` and `e6_decomposition.csv` as its own cell.

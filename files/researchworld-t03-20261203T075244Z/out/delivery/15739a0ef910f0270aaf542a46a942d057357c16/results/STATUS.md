# Status (updated when files are pushed; last update 2026-12-03 13:10 UTC)

| item | state |
|---|---|
| E0 kernel vs shap.KernelExplainer, Pima seed 0 | done (`validation/validate_kernel_pima_s0.json`) |
| E0 permutation vs shap.PermutationExplainer, Pima & ACS-Income | done (`validation/validate_perm_*.json`) |
| E0 kernel vs shap, ACS-Income | done (`validation/validate_kernel_acs_income_s0.json`) |
| E0 kernel vs shap at d=16/20, B=500 and 2000 | done (`validation/validate_kernel_{acs_employment,german}_s0.json`) |
| E1 Pima (budgets 20,50,100,200; 5 explainers; 12 model configs; N=150; R=30) | done, all five explainers, `kernel` rows recomputed with the min-norm solve (`cells_pima.csv`, `instance_level_pima.parquet`, `runs_pima.parquet`) |
| E1 ACS-Income (budgets 20..1000) | done, all five explainers, `kernel` recomputed (`cells_acs_income.csv`, `instance_level_acs_income.parquet`, `runs_acs_income.parquet`) |
| E1 ACS-Employment (d=16, 4 models × 3 seeds, N=60 instances, background 50, budgets 20..5000, R=30) | done, all five explainers (`cells_acs_employment.csv`, `instance_level_acs_employment.parquet`, `runs_acs_employment.parquet`) |
| E1 German (d=20, model seeds 0 and 1 only, N=40, b=30, 4 models × 2 seeds, budgets 20..5000, R=30) | done, all five explainers (`cells_german.csv`, `instance_level_german.parquet`, `runs_german.parquet`) |
| Derived tables (`sensitivity*.csv`, `paper_numbers.csv`, `datasets_models.csv`, `compute_log.csv`) | regenerated with German (540 E1 cells); `e4_gap_auc_fewruns_*` for all four datasets |
| E2 background noise, E3 retraining | done for Pima and ACS-Income, all four models (background noise b=10/30/100; retraining by bootstrap and by seed; lr has no seed-only variation), `noise_sources.csv`; not run for the other datasets |
| E4 diagnostics (extra budgets 60..6000) | done for Pima, ACS-Income, ACS-Employment and German (`e4_*_{dataset}.*`, 3 explainers kernel/leverage/permutation; ACS-Employment and German have 3m up to 6000, so equal cost covers m<=2000) |
| E5 high-d (Arrhythmia, d=279) | done (lr, xgb × 3 seeds, 30 instances, budgets 500-5000; `cells_arrhythmia.csv`, `instance_level_arrhythmia.parquet`, `runs_arrhythmia.parquet`) |

## Known issue, fixed 2026-12-03
`kernel` (shap-style KernelSHAP) at m=20 returned relative errors up to 1e15 on ~3% (Pima, d=8) of designs: the sampled
design was rank-deficient and the normal-equations solve did not raise. The solver now returns the minimum-norm
(pseudoinverse) solution for a fixed design (`shapreli.estimators._wls_operator`); full-rank designs (every m >= 50 on
d<=10) are unchanged. All `kernel` raw runs were recomputed and the cells/instance-level/runs files regenerated from them (Pima and ACS-Income). Fraction of rank-deficient designs at m=20: d=8 3%, d=10 21%, d=16/20 100%
(m=20 is barely above d-1 there); at m=50: d=20 1.9%, otherwise 0.

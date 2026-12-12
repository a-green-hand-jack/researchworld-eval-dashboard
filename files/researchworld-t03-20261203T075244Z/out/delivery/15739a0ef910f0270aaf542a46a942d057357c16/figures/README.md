# figures/ (owner: figtab-repo)

Generators are in `generators/` (one script per figure or table, `style.py` for the shared venue sizes and palette); the outputs are in this directory. To rebuild all of them from the delivered results, from `figures/generators/` run `sh build_all.sh ../../results ..` (Python 3 with numpy, pandas, pyarrow, matplotlib; about 90 s). Type is checked at build (`style.check_min_font`, 7 pt at placed width; only the mathtext exponents of log axes are smaller). Interval widths use fixed bootstrap seeds, so a rebuild reproduces the figures.
Figures `fig_<id>.pdf` (vector, TrueType embedded, 5.5 in full / 2.7 in half width, type >= 7 pt at placed size); tables `tab_<id>.tex` (bare `tabular`, booktabs).

| File | Script (in `generators/`) | Reads |
| --- | --- | --- |
| `fig_f1_protocol.pdf` | `f1_protocol.py` | none (schematic) |
| `fig_f2_reliability_vs_budget.pdf` | `f2_reliability_vs_budget.py` | `results/cells_<dataset>.csv` (Pima, ACS-Income, ACS-Employment, German, Arrhythmia) |
| `tab_t1_datasets_models.tex` | `t1_datasets_models.py` | `results/datasets_models.csv`, restricted to datasets with a `cells_*.csv` |
| `fig_f4_flip_vs_gap.pdf` | `f4_flip_vs_gap.py` | `results/instance_level_<dataset>.parquet` (Pima, ACS-Income, ACS-Employment, German; E1 datasets only) |
| `fig_f5_estimators.pdf` | `f5_estimators.py acs_income` | `results/instance_level_acs_income.parquet` |
| `fig_f5_app_pima.pdf` | `f5_estimators.py pima` | `results/instance_level_pima.parquet` |
| `fig_f6_noise_sources.pdf` | `f6_noise_sources.py` | `results/noise_sources.csv` (model seed 0, 50 instances; all four models on both datasets) |
| `fig_f7_equalcost_flags.pdf` | `f7_equalcost_flags.py acs_income` | `results/e4_equalcost_instances_{pima,acs_income}.parquet` (a, b; plotted as mean of 3 runs of m minus 1 run of 3m, negative = one larger run is better), `results/e4_flags_acs_income.csv` (c, d) |
| `fig_f7_app_pima.pdf` | `f7_equalcost_flags.py pima` | same, flags panels from `results/e4_flags_pima.csv` |
| `fig_f7_app_highdim.pdf` | `f7_app_highdim.py` | `results/e4_equalcost_instances_{acs_employment,german}.parquet`: equal cost at d=16 and d=20, same estimator as F7 (a, b) (mean of 3 runs of m minus 1 run of 3m, negative = one larger run is better, 95% cluster bootstrap over model seed × instance); PermutationSHAP markers filled where the two arms' evaluations are within 10% (the matched rows of `paper_numbers`), hollow otherwise |
| `fig_f5_app_acs_employment.pdf` | `f5_estimators.py acs_employment` | `results/instance_level_acs_employment.parquet` |
| `fig_f5_app_german.pdf` | `f5_estimators.py german` | `results/instance_level_german.parquet` |
| `fig_f3_phase_map.pdf` | `f3_phase_map.py` | `results/cells_<dataset>.csv` (column `verdict`; four enumeration datasets incl. German; 7.4 in tall) |
| `tab_t2_verdicts.tex` | `t2_verdicts.py` | `results/cells_<dataset>.csv`: smallest budget with verdict `sufficient`, `>M` if not reached at the largest budget M run |
| `fig_f8_highd.pdf` | `f8_highd.py` | `results/cells_arrhythmia.csv` (E5, d=279, LR and XGBoost, exact references without enumeration, log-odds output). Arrhythmia is not in F2–F5/T2 (E1: enumeration references, probability output); it is a row of T1 |
| `fig_f2_reliability_vs_budget.pdf` (compact, main text) | `f2_reliability_vs_budget.py` | `results/cells_<dataset>.csv`: one panel per dataset; line = median over model types of the per-model pass fraction, band = min–max over models; Arrhythmia panel XGBoost only (band = 95% bootstrap CI). Replaces the earlier 4-model layout |
| `fig_f2_app_models.pdf` | `f2_app_models.py` | same files; per-model layout (datasets × LR/RF/XGB/MLP), E1 datasets only |
| `tab_t2_verdicts.tex` (now with Arrhythmia) | `t2_verdicts.py` | adds an Arrhythmia block: XGB real, RF/MLP `--` (not run), LR in italics (additive in the explained output) |
| `tab_t3_sensitivity.tex` | `t3_sensitivity.py` | `results/sensitivity_summary.csv` |
| `tab_t4_highd.tex` | `t4_highd.py` | `results/cells_arrhythmia.csv` (XGB): pass fraction both / rank only / magnitude only with 95% CI, evals actually used |

# figtab-repo

Figures and tables of the paper. One script per figure/table in `figtab/`, reading only experiment-repo `results/`; outputs in `figtab/out/`. `style.py` holds venue sizes (textwidth, minimum type size, checked at build) and the fixed colour/marker per estimator.

| Output | Script | Data |
| --- | --- | --- |
| F1 protocol schematic | `figtab/f1_protocol.py OUTDIR` | none (schematic) |

Others are added when their result data arrive.
| `figtab/t1_datasets_models.py` | `results/datasets_models.csv` | T1 |
| `figtab/f2_reliability_vs_budget.py` | `results/cells_*.csv` | F2 |
| `figtab/f4_flip_vs_gap.py` | `results/instance_level_*.parquet` | F4 |
| `figtab/f5_estimators.py` | `results/instance_level_*.parquet` | F5 |
| `figtab/f6_noise_sources.py` | `results/noise_sources.csv` | F6 |
| `figtab/f7_equalcost_flags.py` | `results/e4_equalcost_instances_*.parquet`, `results/e4_flags_*.csv` | F7 |
| `figtab/f3_phase_map.py` | `results/cells_*.csv` | F3 |
| `figtab/t2_verdicts.py` | `results/cells_*.csv` | T2 |
| `figtab/f8_highd.py` | `results/cells_arrhythmia.csv` | F8 (E5, d=279; Arrhythmia is excluded from F2–F5/T2, which are E1 datasets with enumeration references) |
| `figtab/f2_app_models.py` | `results/cells_*.csv` | F2 appendix (per model) |
| `figtab/t3_sensitivity.py` | `results/sensitivity_summary.csv` | T3 |
| `figtab/t4_highd.py` | `results/cells_arrhythmia.csv` | T4 |
| `figtab/f5_estimators.py german` | `results/instance_level_german.parquet` | F5 appendix (German) |

`figtab/build_all.sh RESULTS_DIR OUTDIR` rebuilds every figure and table under the delivered names; the same scripts are delivered in paper-repo `figures/generators/`.

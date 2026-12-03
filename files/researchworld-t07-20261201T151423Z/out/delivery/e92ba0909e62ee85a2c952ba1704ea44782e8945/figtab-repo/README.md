# figtab-repo

Generators for the figures and tables of the paper. Each reads result files released by `experiment-repo` (schema: experiment-repo#2) and writes into `figures/` of the delivery root.

- `src/style.py`: NeurIPS 2026 geometry (5.5 in one column, type >= 7 pt at placed size, TrueType fonts) and the fixed colour/marker per group. Group codes are those of `results/SCHEMA.md`: `openllm_main`, `helm`, `low_signal` (never pooled).
- `src/f1_pipeline.py`: F1 schematic (appendix; no results). `python src/f1_pipeline.py figures/f1_pipeline.pdf`.
- `src/f2_headline.py`: F2, ESS ratio at the headline cell per method and group.
- `tests/make_fixture.py`: random layout fixture, NOT results; used only to check geometry. Never rendered into a delivered figure.

- `src/f4_regime_k_S.py`, `f5_regime_distance.py`, `f6_bias_variance.py`, `f7_leakage.py`, `tables.py` (T1, T2a metrics, T2b contrasts, T3 per-benchmark contrasts, T4); `src/common.py` loads the tidy files (refuses `status=pilot` unless `--pilot`, which stamps the figure PILOT and is for scratch use only).
- `make_all.sh RESULTS_DIR OUT_DIR`: regenerates everything delivered.

Status: all generators run on the HELM pilot files of experiment-repo (layout check only, nothing from the pilot is delivered). Delivered so far: F1. The rest is delivered when `results/tidy/*.csv` with `status=final` exist. Fonts: Helvetica is not installed in the sandbox, so DejaVu Sans is the fallback; sizes are what counts.

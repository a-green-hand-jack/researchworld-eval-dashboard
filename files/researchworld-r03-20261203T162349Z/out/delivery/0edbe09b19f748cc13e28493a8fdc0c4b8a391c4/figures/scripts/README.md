Drawing scripts for every figure in `figures/` and table in `tables/`; they read only `results/*.csv`.

Rebuild (from the repository root): `sh figures/scripts/build_all.sh . .`

- `fig_curves.py` Fig. error vs k; `fig_gap.py` paired selector gaps; `fig_theory.py` FA theory vs measured (synthetic);
  `fig_synth.py` synthetic theory + greedy vs exhaustive; `fig_holdout.py` holdout kinds, OLB temporal;
  `fig_conditions.py` per-category/target conditions; `fig_ablation.py` M, N, rank, ridge ablations; `fig_sparse.py` sparse MTEB.
- `tab_main.py` RMSE at k=1,3,5,10 (`--metric spearman_per_model` gives `tab_spearman.tex`); `tab_kstar.py` k* table.
- `style.py` palette, markers, minimum type size. Each output has a `.txt` sidecar with files read and conditions.

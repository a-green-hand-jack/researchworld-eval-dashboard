# Result-file contract (figtab-repo reads these; `analysis` writes them)

Proposed in `experiment-repo` issue #3; `figtab/io.py:SCHEMA` is the machine-readable version and fails with the missing column named.
`cell_summary` (one row per dataset, model, arm, budget_evals, k, stratum, measure, threshold): `is_default_budget`, `enumerates_exactly`, `n_instances`, `n_non_tied`, `pass_share`, `ci_lo`, `ci_hi` (cluster bootstrap over instances, computed by analysis).
Primary rows used by Fig 1: `stratum = non_tied@0.05`; (`top1_agree`, k=1, threshold 0.95) and (`jaccard_k`, k=3, threshold 0.8).
Others (`doubling_effect`, `variance_sources`, `diagnostics_summary`, `linear_validation`, `cells_not_run`): see `figtab/io.py`. Absent cells are absent rows.

`noise_bias` (Table 2; one row per dataset, model, arm at a named budget): `d`, `budget_label` (e.g. `default`, `8d`), `is_default_budget`, `enumerates_exactly`, `noise` (pass share of run-vs-run top-1 conclusion, non-tied) and `bias` (the same measure run-vs-truth, i.e. against the exact/reference attribution), each with `_lo`/`_hi`. Rows with `enumerates_exactly` print "exact" for noise.
`linear_validation` (Fig 2; analysis's published file): `game`, `arm`, `n_samples`, `n_coalitions`, `top1_sim/pred`, `jac3_sim/pred`.
`variance_sources` (Fig 5; analysis's E3 file): `dataset`, `model`, `budget` (coalitions; 0 for `retrain_exact`), `source` in explainer/background/retrain/retrain_exact, `n_instances`, `top1`, `jac3` with `_lo/_hi`. `model_accuracy` (Table B): `dataset`, `model`, `cell`, `acc`, `auc`. `diagnostics_summary` (Table 3 and Fig 6a): `diagnostic`, `metric`, `value`, `ci_lo`, `ci_hi`.

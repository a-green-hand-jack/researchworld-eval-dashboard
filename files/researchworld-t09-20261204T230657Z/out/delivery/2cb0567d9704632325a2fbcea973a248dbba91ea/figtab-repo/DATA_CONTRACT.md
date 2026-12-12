# What the figure/table generators read (the data contract)

`figtab-repo` draws; it does not compute results. Each generator reads files that `experiment-repo` delivers and fails loudly if a column is missing. Files are tidy (one row per record), Parquet or CSV, with a `README`/schema giving the commit of the code that wrote them.

## A. `cells` : one row per (cell, replicate)  — feeds Fig. 2–6, Tables 1–3
| column | meaning |
|---|---|
| `graph` (`ER,RR,SBM,BA,WS,stanford3,egofb`), `n`, `dbar` (mean degree), `graph_seed`, `graph_variant` (full / thinned(q) / subsampled) | graph and its degree sweep |
| `mechanism` (a–g, label), `normalised` (bool), `sigma`, `baseline` (flat / degree-dependent) | outcome model |
| `design` (bernoulli, cluster, mixed_p, staggered), `p`, `design_params` | assignment design |
| `estimator` (dm, hajek, chin_ols, hu_select, ridge, spline, gbm, rf, gcn, oracle, cortez, pinv), `feature_map` (fraction, count, both, interacted, two_hop, count_demeaned, NA) , `role` (baseline / benchmark / method) | what was estimated |
| `rep`, `seed`, `tier` (confirmatory / exploratory) | replication identity |
| `gate_true`, `gate_hat`, `se_boot` (assignment-respecting), `ci_lo`, `ci_hi` | one estimate |
| `tau_direct` | direct effect (for normalisation checks) |

Per-replicate rows let the generator compute bias, SD, RMSE, bias²/variance, coverage, wrong-sign probability, **and the Monte-Carlo SE of each**, by one shared function (`figtab/stats.py`). If only aggregates are shipped, they must include the MC SE of every metric and the number of replications.

## B. `theory` : one row per (graph variant, feature_map, mechanism, design)  — Fig. 2, 3
`var_pred` (H1 formula, iid-noise), `var_pred_sigma0` (heterogeneity-only if available), `bias_proj` (exact projection), `kappa_s`, `cover_d010`, `cover_d025`, `leverage`, `d_H`, `dbar`, `var_d`.

## C. `diagnostic` : one row per (cell) — Fig. 6
leverage, endpoint coverage, model-disagreement (fraction vs count vs two-hop; structured vs flexible), `se_boot`, `abs_err`, `held_out_group`.

## D. `exposure_curves` : Fig. 1 — exact `h(f)` for the example mechanism and the design's exposure distribution (degree d grid). Fig. 1 is computed from these closed forms; if not shipped, `fig1.py` computes it from the Binomial(d,p)/d law and a stated h and says so.

Conventions the plots rely on: every row says graph, n, dbar, mechanism, design, estimator/feature map, sigma, replications; `gate_true` exact; oracle = `role=benchmark`; exploratory rows flagged by `tier`.

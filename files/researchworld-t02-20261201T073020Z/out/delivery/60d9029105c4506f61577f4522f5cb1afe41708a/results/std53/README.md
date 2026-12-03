# std53: p=53, standard parametrization, all main1 seeds (3000-3005 pass 1, 3006-3009 pass 2 in the selected cells)

Computed by `bash reproduce.sh` at code commit `08ac19d` (preregistrations v1 a52be2b, v2a a43d3b0, v2b b0ff861, v2c in `prereg/`).

- Parameters: p = 53, parametrization = standard, lr 0.003, wd 1.0, step budget 30000, stop rule val95 (window 3000), one layer, head_dim 16, d_mlp = 4d, full batch AdamW (betas 0.9, 0.98).
- Primary criterion: held-out accuracy 0.95, theta = 10 (delayed event D); robustness subdirectories use 0.99, val loss, theta 3 and 30.
- Real-label runs: 706 (89 cells); random-label data: main1 random labels, seeds 4000-4005.
- Seeds in real-label cells: [3000, 3001, 3002]...3009 (10 distinct).

## Files
- `M.csv`: per width d: `M_hat` (random-label capacity: n at which P(fit)=0.5, logistic in ln n), `M_ci_lo/hi` (bootstrap over seeds; the CI of a width whose P(fit) never crosses 0.5 in the n grid is the grid bracket), `identified` (False: every run fit at every n, M is only a lower bound = the largest n), `all_fit_in_grid`, `transition_width_w`, `gamma_hat/ci` (slope of ln M on ln d), protocol columns. `M_runs.csv`: per run `fits`.
- `edge.csv`: per n: `d_edge` (width at which the fitted P(D) crosses 0.5), `ci_lo/hi`, `d_mem` = M^-1(n) from the fitted M law, `level_ratio` = d_edge/d_mem, `diagnostic` (n used in the edge fit), `in_grid_range` (d_edge inside the measured width grid), `n_cells`, `theta`, `threshold`; one-row fits repeated on every row: `beta_hat` (slope of ln d_edge on ln n), `gamma_hat`, `r_hat` = beta*gamma with CIs. `fit_params.csv`: the same one-row fit incl. `a` (intercept: d_edge = exp(a + beta ln n)) and its CI.
- `delay.csv`: per (d, n) cell, Kaplan-Meier medians with bootstrap CI of the three delay forms: `t_train99`, `t_val95` (steps and in tau = 1/(lr wd) units) and the ratio `t_val95/t_train99` (`delay_ratio95` excludes runs at the evaluation resolution, `delay_ratio95_all` includes them), `censored_fraction`, `n_runs`, `n_at_resolution_limit`.
- `regime_counts.csv`: per cell the number of runs in each regime R1 (no fit), R2 (joint), R3 (grok = delayed generalization), R4 (stuck), inc (inconclusive); theta = 10 and criterion val acc 0.95.
- `boundary_n_hi.csv`, `boundary_d_lo.csv`, `P_D_grid.csv`: model-free boundaries of D (n_hi(d), d_lo(n), by linear interpolation of P(D) in the log grid; `status`: crossing | below_grid | above_grid | none), P(D) per cell; `boundary_delta.json` = delta (n_hi ~ d^delta, >= 3 widths with a crossing) with CI; `boundary_delta_draws.npy` its bootstrap draws.
- `summary.json`: all fitted quantities with CIs. `robust_crit_{99,loss,95t3,95t30}/`: the same files for the 0.99 val-accuracy criterion, the validation-loss criterion and theta = 3 / 30 (fewer bootstrap reps).

# Run status (update on every push)
| grid | claim | state |
|---|---|---|
| e1 | C1 iid slice, n x d x p x sigma (ER, R=400) | done (R=400, 150 cells; sandwich not run in 6 cells with n(d+1)^2 > 3e7) |
| e1b | C1 across graph families | done (R=300) |
| e2 | C2 bias vs exact projection, kappa x shape x p x d x sigma (R=200) | done (R=200, 320 cells) |
| e2b | C2 plateau in n | done (R=200) |
| e3 | C3 regression vs HT crossover | done (R=300; HT exact) |
| e3c | C3 relaxed Hajek at delta 0.1/0.25/0.5/0.75, same draws as e3 | done |
| e4 | C4 collapse across graphs (pilot-size, R=200) | done (R=200, 261 cells; sandwich not run in the 9 Stanford3 q=1 cells) |
| e5 | C7 GCR cluster scale | done (R=150, 112 cells; Hájek-relaxed not run under GCR) |
| e6 | C5 mechanism x method map | done (R=100, 60 cells = 6 graphs x 10 mechanisms, 6000 rows; HT defined only where an extreme-exposure unit exists, see results/README.md) |
| e7 | C6 diagnostic, interval (pre-registered; R=120) | done (R=120, 480 cells, 57 600 rows; F9) |
| e8 | C7 staggered rollout at matched measurements | done |
| e9 | C1/C6 standard errors as n grows (iid, HC2, HC3, sandwich, CRVE, resampling) | done (R=100, 48 cells) |
| e10 | design-only variance (assignment redrawn only), same standard errors | done (R=500, 128 cells) |
| e11 | D4 degree transport + post-selection estimators (PREREG addendum of 2026-11-23, fixed before generation; R=100, 56 cells) | done, 56 cells (5 600 rows); `summary/e11_cells.csv`, `e11_rank.csv`, `e11_est.csv`, `e11_sel.csv` (not in `cell_metrics`: no standard-error columns) |
| e7z | C6 replay of the e7 draws with the noise-aware D1 | done, 480 cells; `summary/d1fp_e7z.csv` |
| e12 | C3 θ x δ sweep with data-driven δ (PREREG add. 2 A) | done (76 cells, R=200); `tidy/c3_theta_delta_pairs.csv` |
| e13b | C6(d)/H9 kernel bound with M_in/M_out split (add. 4 A; replaces e13) | done, 792 cells (31 680 replicate rows aggregated to the 792 cells of `h9_cells.csv`, 360 inside the declared class; real-graph cells included); `summary/h9_*.csv`, `tidy/h9_cells.csv`, `tidy/h9_kernel.csv` |
| e14 | D1 false-positive curve, correct model (add. 2 C) | done, 160 cells; `summary/d1fp_curve.csv` |
| e15 | γ/β sweep, spillover recovered (add. 2 D) | done, 60 cells; `summary/gamma_recovered.csv` (`recovered` = (τ̂−β)/γ = 1 + bias/γ; DM = 0, unbiased = 1) |
| e16 | C4 n at fixed d, d²/n test (add. 2 E) | done, 120 cells; `summary/n_fixed_d.csv`, `n_d2n_bins.csv` |
| e17 | H4 observed-graph error map (add. 3) | done (60 cells, R=100); `summary/h4_cells.csv` |
| e18 | C1 Bernoulli vs fixed-size assignment (add. 4 B, B′) | done, 84 cells; `summary/e18_cells.csv`, `e18_paired.csv` |

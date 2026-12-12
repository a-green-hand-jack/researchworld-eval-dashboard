# Input schema (proposed to `experiment-repo`, issue experiment-repo#2)

Scripts read `$FIGTAB_RESULTS` (default `results/`) for `<name>.parquet|csv`.
Estimators are never recomputed here; CIs are the analysis' own.

- `km_cells` (Fig. 1, 2): arch, width, f, eta_lam, metric (delta_tau|delta_steps|t_gen), median, ci_lo, ci_hi, n, n_censored, lower_bound, seed_set (+ param, alpha_init for Fig. 2).
- `scorecard` (Table 1; Outline rev. 3): id, committed_in, refuted_if, expl_value, expl_ci_lo, expl_ci_hi (seed ids 0-2), conf_value, conf_ci_lo, conf_ci_hi (seed ids >=100), n_conf, verdict (supported|refuted|undecided|not run|descriptive). One row per prediction; descriptive rows (P-crit-1) and "exploratory scan vs PREDICTIONS.md as written" rows use the same columns.
- `predictor_comparison`: not produced (Table 2 dropped, Outline rev. 20).
- `runs` (Fig. 3a): run_id, arch, width, f, eta_lam, seed, t_fit, t_gen (+ the columns experiment-repo#2 lists). `curves` (Fig. 3a): run_id, step, norm (+ acc, loss, group norms).
- `floor_cells` (Fig. 2b): width, quantity (delta_tau|floor|net), median, ci_lo, ci_hi, lower_bound, seed_set. Fig. 2a reads `km_cells` rows with param in {standard, mup, alpha} and alpha_init.
- `norm_scaling` (Fig. 3b, appendix CV): arch, width, params, quantity (norm_gen; norm_eq is not run), median, ci_lo, ci_hi, cv, n, seed_set, param, tag. Fig. 3b draws confirmatory cells only, as three series by (param, tag): (standard, t1_main) primary, (standard, t1_lrmult), (muP, t1_mup); noise-pilot and exploratory cells are not drawn. `norm_slopes` (Fig. 3b): quantity, slope, ci_lo, ci_hi, band_lo, band_hi (empty when no acceptance band is committed for it).
- `interventions` (Fig. 4): width, kind (rescale|rescale_matched|constrained_eta|constrained_angular), x (s, or R/|theta_c|), ratio (Delta_tau / untreated control of the same width), ci_lo, ci_hi, n, n_censored, lower_bound.
- `regime_grid` (Fig. 5a): arch, width, f, eta_lam, param, seed_set, tag, n, regime_class (modal), frac_C0..frac_C3 (share of seeds). One f and one eta_lam: stacked bars per width (confirmatory, standard, t1_main); with two or more f the generator stops and asks for the width x f map. `capacity` (Fig. 5b): arch, width, params, variant (C_eff|C_0), c_lo, c_hi, lower_bound (c_hi = inf: drawn as an upward arrow at c_lo), n_train_f03 (the rho = 1 line), grid_max (the probe grid limit).
Appendix figures (C0 reproduction, seed noise, sensitivity, capacity curves) follow once their tables exist.

Outline rev. 6 additions (Fig. 1-3):
- `predictions` (committed predictions drawn before the data; copied from `idea-repo/PREDICTIONS.md` with the commit): id, arch, quantity, width, lo, hi, committed_in. Quantities used: `delta_tau` (P1 boxes at held-out widths; optional column `status` = `withdrawn` draws an interval dotted and unhatched, as the narrower A3.1 intervals are no longer a rejection line), `delta_tau_law` (row with coef, exponent, ref_width: the committed power law), `lr_mult_star` (P3 interval for m*; lo, hi), `norm_gen` (P4 band; lo, hi). Fig. 1-3 draw what is present and nothing else.
- `collapse`, `collapse_fit`, `predictions` P5 rows may carry a `look` column (`seeds <= N`): Fig. 2 draws the last look (or `FIGTAB_LOOK`), records it in the numbers file; `delta_tau_rhat_abs` (Delta_tau units) is drawn when present, else `delta_tau_rhat`.
- `lr_multiplier` (Fig. 2b, P3): width, lr_mult, median, ci_lo, ci_hi, n, n_censored, lower_bound (median delay in steps). The large-width reference is read from `km_cells` (delta_steps, standard).
- `km_cells`: when `ci95_lo`/`ci95_hi` are present they are drawn as the interval (the file's `ci_lo`/`ci_hi` are 90 %).
- `km_cells` also needs `params` (twin axis of Fig. 1) and seed_set values `exploratory` / `confirmatory` (never pooled; exploratory cells are drawn as grey crosses next to the confirmatory ones).
- Appendix: `app_floor_decomposition` (from `floor_cells`), `app_norm_cv` (from `norm_scaling`), `app_seed_noise`, `app_reference_curves` (from `runs`, `curves`).

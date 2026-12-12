# Figure and table plan: one claim each (claims are story-repo's Outline, rev 7)

Venue NeurIPS 2026: text width 5.5 in, 8 pt minimum, Type 42, booktabs. Main text: F1, F3, F5, F6, F7, F9, T1, T2. Appendix: F2, F4, F8, T3, T4, T5, T6, T7.
Status: all items regenerated from the refreshed results (paper-repo `dev` 114bcb2) and delivered to paper-repo `dev`.

| id | claim | status | file |
|---|---|---|---|
| T1 | C0 mechanisms and calibration | delivered | `tables/t1_mechanisms.tex` (+ `t1_calibration_full.tex`) |
| F1 | C4 regime map and break-even s* (sign-error panel dropped: rate about 0 at sigma <= 1; d = 5 points measured, no arrow) | delivered | `figures/fig1_regime_map.pdf` |
| F3 | C2, C3 bias and SD against d and p | delivered; (c) fine p grid, measured bias zero and exact predicted bias drawn | `figures/fig3_bias_sd.pdf` |
| F5 | C4 tiers G, A, O against DM | delivered; Tier O row relabelled "fitted shape" (experiment-repo#9: weakly identified, plotted as given) | `figures/fig5_tiers.pdf` |
| F6 | C5 cluster designs | delivered | `figures/fig6_cluster.pdf` |
| F7 | C6 diagnostic (negative result) | delivered; absolute held-out R^2 of log RMSE in panel titles and legend (`diagnostic_absolute.csv`) | `figures/fig7_diagnostic.pdf` |
| T2 | C6 acceptance rule | delivered | `tables/t2_acceptance.tex` |
| F9 | C8 coverage against bias/SD and L | delivered; population = `figure:` rows of `c8_coverage.csv` (settled, experiment-repo#9) | `figures/fig9_coverage.pdf` |
| F2 | C1 variance = sigma^2 L / n (noise part), exponents | delivered | `figures/figA2_variance.pdf` |
| F4 | C3 p-dependence at every degree | delivered | `figures/figA4_p.pdf` |
| F8 | C7 edge noise and real against synthetic | delivered | `figures/figA8_robust.pdf` |
| T3 | regime shares and coverage by factor (no sign-error column: no per-row table of it) | delivered | `tables/t3_regime.tex` |
| T4 | C10 (P6) coverage of the sensitivity interval at the frozen kappa-hat against HC0 and equal-width controls, confirmatory block (appendix) | delivered | `tables/t4_p6_coverage.tex` |
| T5 | C10 (P6) estimated against true curvature (appendix) | delivered | `tables/t5_p6_curvature.tex` |
| T6 | C12 SNIPE(1), SNIPE(2) against the Chin regression (appendix; four panels, D = cells where SNIPE wins and who wins there, Outline rev. 24) | delivered | `tables/t6_snipe.tex` |
| T7 | C13 corner-cell rule against the measured winner (appendix; bar unreachable and not met; wrong predicted wins and variance ratio in panel B) | delivered | `tables/t7_crossover.tex` |

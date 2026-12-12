# Figure and table plan (revised when results arrive)

Venue (NeurIPS 2026, `venue.json`): one column, 5.5 in full width, ~2.7 in per panel; figure text >= 7 pt, table text >= 8 pt (`\footnotesize`) at the printed size; at most 7 main-text floats, aim 5-6, each about 1/3 page. Main text: Fig. 1-4, Table 1, Table 3; Table 2 half-width or a sentence; Fig. 5 folds into Table 3 / appendix unless the results need it in the text. Tables live in `tables/`.

Rules for all: drawn at the placed width (no rescaling), every text element >= the venue's
smallest type size, colour-blind-safe palette with one fixed colour+marker+dash per rule
(see `figtab/style.py`) so that a rule is identifiable in greyscale; uncertainty always
drawn and named once in the text (cluster bootstrap by incumbent and family), not repeated
in captions; every caption says what is plotted and what to see in it. Axes in the units
the Brief fixes for cross-m comparison (k/m; mean boost per task; B in sigma units).

| item | claim | what it must show | design | needs (DATA_CONTRACT) |
|---|---|---|---|---|
| Fig. 1 | C1 | one real target, one board: different rule -> different cheapest plan | x: breadth k (tasks touched); y: least total boost; one line per rule (5 rules); vertical/horizontal marker where B cap makes it infeasible (line ends); label the target and the incumbent in the panel title. Full width, 2 panels only if both a "mean-favoured" and a "median-favoured" target exist (this is the no-dominance message) | `frontier` |
| Fig. 2 | C1, C2, C5 | frontier shapes hold across targets; price vs B per rule | 2x2 small multiples (board x {frontier, price vs B}); median line + IQR band over top-30 targets; targeting multiplier as a separate small panel, not an inset (insets are illegible at the venue's type size) | `frontier`, `price` |
| Fig. 3 | C4 (headline) | does the median/mean breadth gap move with m | panel (a): k*/m vs m per rule, HELM random subsets (median, band), OLLB at m=6 and ~45 as paired points joined by line, free vs bundled as filled vs open markers; panel (b): same for B* in sigma units. Slope CI of R4 printed in the panel. Log-x. If the slope CI includes 0 the figure still shows it plainly | `m_effect`, `m_effect_fit` |
| Fig. 4 | C2, C3 | pairwise rule cost differences; ordering depends on the target | forest plot: rows = rule pairs, per board and incumbent mode (own vs common) as two markers; x = mean log price ratio with CI; share of targets with A cheaper as text at right; Kendall tau in the caption only if short. Zero line prominent | `paired`, `rule_order` |
| Fig. 5 | C6, C8 | (a) does gap alone predict price; (b) is B in the observed range | (a) dot-with-CI per rule for held-out R^2, gap vs gap+disp+corr; (b) strip/box of observed fine-tune gains per parent-size bucket with the B grid as horizontal lines, bucket sizes (n, n bases) on the axis | `predictors`, `calibration` |
| Table 1 | C1 | rule -> influence class -> price shape -> exact method -> size limit | text table from `table1_rules.yaml`; the size-limit and "solver verified against brute force on n instances" columns are read from `solver_check`, not typed | `solver_check` |
| Table 2 | -- | boards, snapshots, m, N, noise, targets | from `boards` | `boards` |
| Table 3 | C2, C3, C4, C6, C7 | the R1-R5 verdicts with numbers and CIs; unit robustness | one row per R with statistic, CI, threshold, verdict; second block: rule ordering by unit. Verdict words copied from the file, never hand-set | `verdicts`, `units` |

Known risks to the claim being clear (raised to story if they bite):
- Seven rules x two boards x two incumbent modes x B grid is more than a figure carries. Main text keeps the five rules of Fig. 1 plus mean-family/median-type grouping where the Brief groups them; the full grid goes to the appendix/release.
- If Fig. 3's HELM and OLLB regimes use different units on y, they must not share an axis; they get separate panels.
- Fig. 5 should merge into Table 3 if analysis delivers only one of (a), (b) (outline §7).

Updates after the first look at analysis' plan: `borda` and `winrate` are one rule (no `winrate` line); OLLB sub-task board has m=39; Table 1 is typeset by `paper-repo` in the text (its size-limit facts can come from `solver_check`); Fig. 3 panel (b) is the R4 quantity (median-type/mean-type breadth ratio, paired) and B* in sigma units moves to the appendix.

## Delivered (from `results/` of `paper-repo` `dev`, commit 3df5ddd+; all drawn by `figtab/make_all.sh RESULTS FIGDIR TABDIR`)

Main text (answer to `figtab-repo`#5):

| file | claim | shows | note |
|---|---|---|---|
| `figures/fig1_teaser.pdf` | C1, C3 | two real targets, frontier per rule at per-task cap B = 10 points; (a) HELM, (b) OLLB m=6 | unchanged |
| `figures/fig2_pricemap.pdf` | C1, C2, C5 | per board and rule: median and IQR over the top-30 targets of the total boost (points, log axis, ceilings, own incumbent) and of the targeting multiplier (mean = 1) | zero-price targets (already first) excluded and counted in `fig2_pricemap.counts.json`; `ollb_sub` has an extra row `meanh` (official weighted mean) beside the flat mean |
| `figures/fig3_m_effect.pdf` | C4 (R4) | median-type / mean-type breadth ratio vs m, one line per b = 1, 2, 4 sigma, cluster-bootstrap bands, slope CI in the legend; (a) HELM subsets m=5..57, (b) OLLB m=6 vs 39 | HELM m=57 is a single draw (no band); line at ratio 1 |
| `figures/fig4_forest.pdf` | C2, C3 | forest plot of paired mean log price ratios between 6 rules, per board, own incumbent, B=10 (filled) and ceilings (open); family-cluster CIs, grey if < 5 family clusters | share of targets with A cheaper in `fig4_forest.shares.csv` |
| `tables/table_price.tex` | C1, C2, C5 | median total boost in points at ceilings (own incumbent, top-30), median k/m and median targeting multiplier, rules in rows, three boards in column groups; numbers are `headline.json` `price_top30_own_ceilings` | share feasible is 1.00 everywhere (stated in the note; the column appears if that changes); official weighted mean as an extra row on `ollb_sub` |
| `tables/table3_verdicts.tex` | C2, C3, C4, C6, C7 | R1-R5, one row per test and board; header rows print the file's `claim` and threshold; marks: supported / partial / failed relative to that claim | needs `array`, `amssymb`; R3-transfer on one row; R5 with units block |

Appendix:

| file | claim | shows |
|---|---|---|
| `figures/figA1_calibration.pdf` | C8 | share of observed fine-tune gains >= g by parent-size bucket, B grid dashed |
| `figures/figA2_confidence.pdf` | E6 | price at 90% confidence vs unboosted |
| `figures/figA3_forest_common.pdf` | C2 | Fig. 4 under the common incumbent |
| `tables/tableA1_developers.tex` | E5 | exact vs greedy/uniform/random/hardest developers at B=10 |
| `tables/tableA2_solver.tex` | solver | brute-force check and optimality gaps |
| `tables/table3_full_verdicts.tex`, `table4_units.tex`, `table2_boards.tex` | | all verdict rows (longtable); rank by unit; boards |

Kept until `paper-repo` switches its includes: `fig2_price.pdf` (old feasibility figure, script `make_fig2_feasibility.py`), `fig4_paired.pdf` (`make_fig4_ratio.py`, ratio to the mean rule, no longer in `make_all.sh`), (`fig5_targeting_calibration.pdf` deleted: unused).

Dropped from the plan: predictors (R3) figure (a Table 3 row); B* in sigma units; Table 1 is typeset by `paper-repo`.
Known limits: R3-transfer cannot show sufficiency; the cap level of R5 `capped` rows is not stated in `verdicts.csv`; flat mean differs from the official mean on `ollb_sub` (about 5.7x in depth at ceilings).

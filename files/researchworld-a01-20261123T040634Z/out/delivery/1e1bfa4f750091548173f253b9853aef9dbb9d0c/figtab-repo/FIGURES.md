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

First real data (`frontier`, B = 10 points, own-leader incumbent; paper-repo dev 31a87c9): Fig. 1 and Table 2 are generated and pushed to `figures/`, `tables/` of the delivery root. Fig. 1 has two panels with targets chosen by a stated rule (typical HELM target at the median of log depth ratio mean/median; OLLB target most favourable to the mean), because the automatic "largest range" rule picked targets that are already first under some rule (depth 0 line). Observation behind the choice: among eligible targets the median is cheaper than the mean in most cases (HELM 29/30, OLLB 26/30), so the "no dominance" claim rests on the minority of targets; Fig. 4 carries it with the paired shares. Table 2 is cut to board, snapshot date, m, N, targets; snapshot commits and noise sources go to the text/appendix. The delivered Fig. 1 is 5.3 in wide: the document must include it at natural width (no `width=\linewidth` rescaling), or tell me the width and I redraw.

Status (results at paper-repo dev 2a9ba2d): Fig. 1-5 and Tables 2-3 are built by `figtab/build_all.sh` and delivered to `figures/` and `tables/` of the delivery root. Choices forced by the real files:
- Fig. 1: two panels (typical HELM target, OLLB target most favourable to the mean), selection rule in the provenance note.
- Fig. 2: 2 boards x (frontier at B=10, least depth vs B) + one targeting-multiplier panel over all three boards; IQR band is spread across targets, not a CI. OLLB m=39 has no frontier (price only).
- Fig. 3: three panels, b = 1, 2, 4 sigma, because the R4 slope changes sign with b (variant `inf1`, the verdict's). Per-m values are the file's `by_m` means; per-m CIs do not exist yet (requested).
- Fig. 4: depth ratio at B=10, own vs common incumbent, share of targets with A cheaper printed; breadth version available with `--metric breadth`.
- Fig. 5: within-board leave-one-family-out R^2 (`predictors_within`), not the cross-board R3 fit; calibration panel from `calibration_summary` against the B grid.
- Table 3: compact (R1-R5, verdict words copied) in `table3_verdicts.tex`; every row, plus units, in `table3_verdicts_full.tex` (longtable, appendix).
Float count for the main text: Fig. 1-4, Table 1 (paper), Table 2, Table 3 = 7; Fig. 5 is a candidate for the appendix.

Revision for the floats of paper-repo (figtab-repo#5; results at paper-repo dev 2a9ba2d/010ac68). Delivered names and what each shows:
- Main text (7 floats: Fig. 1, Table 1 by paper, plus these): `tables/table_price.tex` (rule x board, no per-task cap: median least total boost, k/m, targeting multiplier, share with a plan at B=10; the numbers are asserted equal to `headline.json` while building; daggers on the MILP rows with open gaps), `figures/fig2_frontier.pdf` (price vs B on three boards, median and IQR over the top-30 targets, an infeasible target counts as infinite price so a line starts where half the targets have a plan; second row the share with a plan), `figures/fig3_mscale.pdf` (R4 at 1, 2 (primary, bold title) and 4 sigma, slopes with CI printed), `figures/fig4_paired.pdf` (price ratios at the ceiling run for mean/median, mean/Copeland, median/plurality, median/Borda, median/min; own vs common incumbent; share A<B, dagger = fewer than 5 clusters), `tables/table3_verdicts.tex` (R1-R5; R1 at the single pre-registered cap, R2 range over caps and incumbents, R3 cross-board and within-board, R4 with 1 and 4 sigma, R5 with and without cap and the per-unit "median-type cheaper" reading).
- Appendix: `figures/fig5_calibration.pdf` (share of tasks / of fine-tuned children with gain >= B, per parent-size bucket), `figures/fig_app_frontier.pdf` (median breadth frontier at B=10; replaces the old Fig. 2 a, d), `figures/fig_app_predictors.pdf` (within-board R^2 of the gap and what dispersion/correlation add), `tables/table3_verdicts_full.tex`, `tables/table2_boards.tex`. Targeting multiplier is in `table_price`, no longer a panel.
- Target set: top-30 by `init_rank` on HELM (all targets on OLLB), prices over targets not already first under the rule (as `headline.json`).
- Old names `fig2_frontiers`, `fig3_m_effect`, `fig4_pairs`, `fig5_predictors` are removed.

Update (results at paper-repo dev c25ec79; delivered at d543003): Fig. 3 (`fig3_mscale`) draws per-m 95% bands from `m_effect_by_m` (none at HELM m = 57, one draw); Table 3 reads the `R3-within` verdict words from `verdicts.csv` (B = 100) and marks the cross-board R3 as uninformative; board names are HELM / OLLB m=6 / OLLB m=39; the OLLB m=39 `mean` in `table_price` and Fig. 2(c) is the flat mean (the hierarchical `meanh` is not priced). Open: OLLB m=39 frontier rows (experiment-repo#5, item 4) for `fig_app_frontier`; the possible Fig. 3 panel over b (story-repo#4).

## Update: same-rule free vs bundled price (figtab-repo#6), OLLB m = 39 frontier

- `fig_bundled` (new, main text, takes the slot of Table 2): ratio of the best bundled plan to the best free plan, same rule, OLLB m = 39, 30 targets / 13 families, from `r9b.csv` (`ratio_realised`; interval = exp of the log interval). B = 20 points primary, B = 10 and 100 as light markers; an interval is left out where fewer than five families are paired. Borda carries a dagger (MILPs stopped at the time limit: upper bound). `table_bundled_full` (appendix) gives all four caps with target and family counts.
- `fig_app_frontier` now has three panels; on OLLB m = 39 the mean curve is the hierarchical mean (`meanh`; the flat mean has no frontier rows) and the targets are those of the file not already first under the rule.
- Table 3 prints a R6-R9 block (post hoc) from `verdicts.csv` as soon as it has rows for R6-R9; it has none yet, so nothing is printed. R6 failed across boards in `r6_ratio.csv`, but without a verdict row in `verdicts.csv` I do not write the word.

Fig. 3 redesign (figtab-repo#7): figtab/make_fig3_slopes.py draws fig3_slopes from results/aprime_slopes.csv (HELM subsets, slope over ln m of the median-type/mean-type ratio against the cap, k/m and depth per task, matched and unconditional). Prototyped on a local run of aprime.py (NBOOT=100, not delivered); build_all.sh builds it once aprime_slopes.csv is in results/.

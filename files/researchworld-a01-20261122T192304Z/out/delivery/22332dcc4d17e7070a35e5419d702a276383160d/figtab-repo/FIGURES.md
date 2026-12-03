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

## First look at real frontiers (paper-repo `dev` 31a87c9, `frontier`, B = 10 points, own incumbent)

- Fig. 1 is drawn from real HELM MMLU targets (`figtab/make_fig1.py`, target rules in its docstring and in the provenance note). Panel (a) is the representative target, panel (b) the target where mean is cheaper than median in breadth.
- Finding for story/analysis: on HELM at B = 10, mean needs strictly more breadth than median for 27 of 30 targets (2 the other way, 1 tie); on OLLB m = 6, 26 of 30 (1 the other way). Only 10 of 30 HELM targets have k* > 0 under all five drawn rules, because the others already lead under at least one rule. So "no rule dominates" is a statement about a minority of targets; Fig. 1 shows one such counter-example and says so, and the claim must rest on Fig. 2/4 (all targets) and not on Fig. 1.
- Depth plateaus once the target is feasible (more breadth than k* buys nothing), so Fig. 1 reads as k* (where a line starts) and depth (its level); lines start at an open marker.
- Table 2 prints a shortened snapshot and noise text (the clause before the first parenthesis); the full text, hashes and exclusions stay in `boards.csv`.

## Delivered (results at paper-repo `dev` 971766a)

Fig. 1-5 and Tables 2, 3 are drawn from the real result files (`figtab/make_fig{1..5}.py`, `make_tables.py`); suggested captions in `figures/CAPTIONS.md` of the delivery. Changes from the plan above:
- Fig. 2 is 3 boards x (depth, breadth, share feasible) against B; medians drawn only where >= half the targets are feasible, bands are IQR across targets (a spread, not a CI; a CI table `price_summary` would replace them).
- Fig. 3 reads `m_effect_fit` only: (a) HELM ratio curve at b = 2 sigma, (b) slope CI per rule and b, (c) OLLB change m=6 -> 39 per rule and b. R4's two rows are `failed`; the figure shows the sign flipping with b.
- Fig. 4 is depth at B = 10 on a ratio axis; breadth and ceiling twins are appendix figures. Share-cheaper is in the file but not drawn.
- Fig. 5 is appendix: LOFO held-out R2 (cross-board R2 is far below 0 and is only in `tableA_gap_predictor`) and the observed fine-tune gains against the B grid.
- Table 3 holds R1, R2, R4, R5; R3 and the unit ranks are appendix tables. Table 1 stays with `paper-repo`.
- Open: `verdicts` needs a plain-language reading column; the meaning of `meanh` and of `(cap)`/`(inf)` is asked of analysis (`experiment-repo`#5).

## Revision for paper-repo#5 (results at paper-repo `dev` 6cb8c58)

- Fig. 2 (main) is now 2 rows x 3 boards as asked: share of targets feasible, and median k*/m among the feasible ones, 7 rules, against B; marker area in the bottom row grows with the number of feasible targets; a median is drawn from 3 feasible targets on. The depth row with IQR bands moved to appendix `figA_price_depth`. Population = all targets of `price.csv` (HELM: 79 models, OLLB: top-30), the same as `paper/make_numbers.py`; the earlier `rank_rule > 1` filter is dropped so that the figure and the text agree.
- Fig. 3: four panels (pooled median-type = R4, median, plurality, Copeland), the three budgets b = 1, 2, 4 on the same axes, HELM subsets filled, OLLB m = 6 / 39 hollow and dotted, q10-q90 of the random subsets (`m_effect_curve`), slope with CI printed under each panel.
- Table 3 (main text, at paper-repo's request for page budget): verdict matrix, rows R1 median/plurality/Copeland, R2, R4, R5 (cap), R5 (inf), columns HELM, OLLB m=6, OLLB m=39, cells = verdict word of `verdicts.csv`. The full table (R1 share and paired difference [CI] at the weakest c, R2-R5 with statistic and CI, R3 summary lines) is `tableA_verdicts_full`; the c grid with post hoc c is `tableA_r1_grid`. Figures are saved at exactly the venue text width (`common.fit_width`), so the type is placed unscaled; Fig. 1 is 2.08 in high, Fig. 2 2.52 in.
- Appendix `tableA_nsub` (post hoc control, paper-repo#7 request): R1 against the number of models N (80, 200, 500 = means over 5 draws, full = pre-specified run), c in {1, 1.5}, OLLB m=6 and m=39; panel (a) paired difference [95% CI] (bold if it excludes 0), panel (b) share; from `nsub_r1.csv`. HELM (N=79) not added.
- Table 2 uses the paper's board names, no date column.

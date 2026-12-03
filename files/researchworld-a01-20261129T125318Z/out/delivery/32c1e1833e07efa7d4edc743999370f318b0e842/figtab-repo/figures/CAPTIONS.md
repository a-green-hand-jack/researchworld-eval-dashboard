# Captions and definitions for the figures and tables

For `paper-repo` (`report`): where each item goes, the claim it carries, what to look at, and the definitions a caption needs.
Claim numbers are those of the `Outline` of `story-repo` (v2). Every number in a figure is read from `results/` of the delivery; the
generator of each is in `code/` of `figtab-repo` (README). Figures are 5.5 in wide: include them at `\linewidth`, not rescaled.
Tables are fragments (`\input{tables/...}`); the preamble needs `booktabs` and `array`. Captions go below figures and above tables.

Common definitions (state once, e.g. in Section 4, and cite from the captions):

- **Targets**: the 30 models ranked 2..31 by the mean rule; each target is the model the developer wants to make first.
- **B**: per-task boost budget (largest gain allowed on one task). `rel` B: fraction of the 0-1 score range (0.2 = 20 points); sd units: B times the task's score standard deviation across the board.
- **Cap `top-1`**: each task may be raised to the best score any model has on it.
- **Breadth k\***: the fewest tasks that must be boosted; **depth**: the least total points added; **feasible**: some plan within the cap makes the target first.
- **Median / IQR over feasible targets only.** Feasibility share is shown next to every median because the medians are conditioned on feasibility.
- **Intervals** are family-cluster bootstrap (organisation = first word of the model name on HELM; prefix before `_` on the Open LLM Leaderboard), 4000 draws, seed 20261129, unless the caption of the item says otherwise.
- The mean rule's depth is gap x m and its targeting multiplier is 1 **by construction**; say so, they are identities, not findings.

---

## Fig. 1 `figures/fig_frontier.pdf` (C1, teaser): main text

Claim: for one real target on one real board, the rules do not agree on the cheapest plan, and the cost has a breadth and a depth coordinate.
Target: the model ranked 16 by the mean rule on HELM (Gemini 1.5 Pro, 0409 preview), fixed by the rule "middle of the 30 targets" before the curves were drawn; the rank-2 target is already first, or one task from it, under several rules, so its curves are uninformative (data in `frontier_helm57.csv`).
Layout: x = k, the most tasks that may be raised; y = C(k)/m, the least total points added with at most k tasks raised, per task (score points %, log axis). Each curve starts at k\*, the fewest tasks for which first place is feasible, and is non-increasing. (a) cap = best score of any model on each task; (b) per-task budget B = 10 points.
What to see: min needs the fewest tasks (k\* = 4) and median/75th percentile about 14, but plurality (k\* = 7) is the cheapest in points once it may raise 8 or more tasks (0.36 against 0.41 points per task); the mean and geometric mean need about 28 and 26 tasks and over six points per task, ten times or more the points of min, median and 75th percentile; Borda and Copeland trade breadth for depth along k; in (b) the budget removes min (infeasible) and pushes the mean, geometric mean and Borda to k\* = 37, 37, 42.
Caption must say: geometric mean is exact water-filling on a searched task set (not proved optimal; matched enumeration in 5294 tests); Borda, plurality and Copeland are exact MILP with a cardinality row; median, 75th percentile, min and mean are closed form; C(k) is the running minimum of the solver value (changed 1 row of 3136).

## Fig. 2 `figures/fig_price_vs_cap.pdf` (C1, C2, C2◇, C5): main text, headline

Claim: the price of first place is a triple, and the rule decides which coordinate is expensive.
Layout: columns HELM MMLU (m = 57) and Open LLM Leaderboard sub-tasks (m = 39); rows feasibility share, breadth k\*/m, depth per task (depth/m, in score points %, log axis); x = B (2 to 40 score points, log axis), one line per rule (colour, marker and line style).
What to see: at tight B few rules are feasible; the mean's depth per task is the gap to the leader at every B where it is feasible, while rank and quantile rules need a small fraction of it; the breadth ordering against the mean changes with B and with the board.
Caption must say: medians over feasible targets (top 30), band = interquartile range, drawn for the mean and the median only; a breadth or depth median is not drawn where fewer than 5 targets are feasible (the share row is always drawn); the share row is the selection check.

## Fig. 2 inset `figures/fig_targeting.pdf` (C5): main text, or the own panel next to Fig. 2

Claim: a targeted plan is cheaper than an untargeted one by a rule-dependent factor.
What to see: about 1 for the mean (by construction), a few times for Borda, Copeland and plurality, and up to tens of times for min, median and q25.
Caption must say: multiplier = depth of the best untargeted plan (every task raised by the same amount, the smallest that wins) divided by the optimal targeted depth, per target; dot = median over the 30 targets, bar = IQR, colour = board; the multiplier is at most m (the untargeted plan touches all m tasks).
Maxima (HELM Borda 42.6, Copeland 23.8; the same target, Claude 3.5 Sonnet 20240620) are real, confirmed by `experiment-repo` in `figtab-repo`#3: a near tie (one pairwise margin flips within a few thousandths of a point, so the optimal depth is 0.0043 and 0.0088 total points against 0.183 and 0.210 for the untargeted plan). They are not drawn; if the caption quotes them it must say so; median and IQR are the better summary.

## Fig. 3 `figures/fig_m_effect.pdf` (C4, reported as mixed): main text

Claim: the breadth ratio of a rule to the mean does not rise with m in a way that generalises: its sign depends on rule, board and B.
Layout: rows HELM (random subsets of the 57 subjects) and OLLB sub-tasks (random subsets of the 39); columns B = 0.5, 1, 2 sd; x = m; y = ratio k\*_rule / k\*_mean of breadth fractions, log scale, 1 = no difference.
What to see: curves on both sides of 1 and with different slopes by rule.
Caption must say: geometric mean over random subsets and over the targets of rank 2, 3, 5, 8; band = 95% bootstrap over subsets (500 draws); open marker = the full board (one subset, 4 targets, no band, so it is not an interval); pairs with a zero breadth in either rule are dropped, as in the pre-registered slope test R4; B in sd units of each task; the slopes with intervals are in Table 3 (R4) and `tables/R4_slope_vs_m.csv`. Selection check: the feasible share against m is `tables/E2_breadth_fraction_vs_m.csv` (still owed as a figure; see `figtab-repo`#3).

## Fig. 4 `figures/fig_paired.pdf` (C2◇, C3): main text

Claim (a, R2): no rule is cheapest in depth for 90% of targets. Claim (b, C2◇): under the same incumbent set, rank and quantile rules cost a fraction of the mean's points.
Layout: top row (one panel per board, 4 boards): share of the 30 targets for which each rule has the least depth, dashed line = 90% dominance threshold of R2; top-1 cap. Bottom row: depth ratio rule/mean (log axis, 1 = equal), per board, at the same top-1 cap (the best other score per task over the whole board).
What to see: no bar reaches the dashed line; ratios far below 1 for median, q75, min, Copeland and plurality on HELM (Borda 0.52 with its own rivals, 0.37 with the common set), larger and board-dependent on the OLLB boards, the geometric mean 0.94 on HELM and 0.52 to 0.97 elsewhere, and plurality on OLLB sub-tasks near 1.
Caption must say: ratio = exp(mean over targets of log(depth_rule / depth_mean)); interval = family-cluster bootstrap over the 30 targets; pairs with depth below 1e-4 or infeasible in either rule are dropped (as in R2b), n = pairs kept (n >= 24 in every panel; Borda on OLLB BBH has n = 29 with its own rivals); filled = each rule's own rivals, open = one common incumbent set (the 10 best other models by the mean rule, K_inc = 10; K_inc = 5 changes Borda and plurality ratios, see data_paired.csv after `--kinc 5`); the cap vector is the same in both versions, only the rivals differ; the plurality ratio on OLLB sub-tasks has an interval including 1 (0.92 [0.65, 1.19]) and is the stated exception; Kendall tau of the target orderings is in R3b.

## Fig. 5 `figures/fig_predict_calib.pdf` (C6, C8): main text if room, otherwise appendix with Table 3 carrying C6

Claim (a): the gap to the incumbent predicts price only for the mean (identity); (b): the boost scale evidenced by real fine-tunes depends on parent size.
(a) Held-out R^2 of log(depth/m) on a board never used for fitting (leave-one-board-out over HELM, OLLB sub-tasks, OLLB BBH); filled = gap alone, open = gap plus profile features; marker = test board; symmetric-log x axis (linear in +-1); dashed line = the pre-registered 0.9 threshold. The mean's R^2 = 1 is an identity.
(b) Largest per-task gain over the six OLLB benchmarks of each fine-tune relative to its base, in score points (1 point = 0.01 of the score range), by parent-size bucket; one dot per pair, bar = median with 95% base-cluster bootstrap interval, tick = 90th percentile; dashed lines = the budgets B = 5, 10, 20, 40 points of the price grid (the grid also has B = 2, not drawn: it would overprint B = 5). Buckets with no pair are empty (B is an assumption there).

## Table 1 `tables/table1_rules.tex` (C1): main text, never cut

All 13 rules x influence class x shape of the price x solver, with exactness stated for breadth and for depth (`results/solver_exactness.md`): breadth exact for 13 rules, depth exact for 12, quadratic mean breadth only; the geometric-mean frontier C(k) of Fig. 1 is a task-set search verified by a lower bound (not in this table).

## Table 2 `tables/table2_boards.tex`: main text

The boards: m, N, targets, noise source. Numbers from the grids.

## Table 3 `tables/table3_verdicts.tex` (C2-C7): main text, never cut

The pre-registered tests H1-H5 with the numbers, whichever way they came out.
H1 superscripts: s supported, p partly, f fails, u untestable (fewer than 10 targets feasible for both rules; not a failure). The first H1 value is at the reference budget B_ref, the second at the top-1 cap. The only supported cases are plurality and Copeland on OLLB sub-tasks at the top-1 cap.
H2 and H3 values are those of Fig. 4a and 5a; H4 slopes are those of Fig. 3; H5 is the Kendall tau between rule orderings by feasibility threshold in points and in headroom units (HELM 0.05, BBH24 0.18, sub-tasks 0.73, six benchmarks 0.73).

## Appendix items (drawn)

- `figures/figA_price_vs_cap_bbh_6bench.pdf` (C2, C5 on the other two boards): same layout and definitions as Fig. 2, for OLLB BBH (m = 24) and the six OLLB benchmarks (m = 6). On m = 6 the breadth axis has only the levels k/6; medians over fewer than 5 feasible targets are not drawn.
- `tables/tableA_e5_naive.tex` (C5): breadth of three naive developers as a multiple of the optimal breadth (top-1 cap, median over feasible targets; HELM, OLLB sub-tasks). Columns: optimal breadth k\* (median), then random order, hardest-first, margin-greedy. Every naive developer succeeds on every cell shown (success share 1.00 in `E5_naive_vs_optimal.csv`), so the table shows the breadth they pay, not failures. Source: `tables/E5_naive_vs_optimal.csv`.
- `tables/tableA_size_matched.tex` (robustness): size-matched cap (best score on each task among models no larger than the target) against the unrestricted top-1 cap, on the three OLLB boards: share of targets for which first place stays feasible, and share needing more breadth. Source: `tables/T9_size_matched.csv`. Where m = 6 the cap matters (median feasible 0.17, plurality and min 0.57); on the sub-task boards it hardly does.

- `figures/figA_depth_units.pdf` (C2◇, unit check R2c): depth ratio rule/mean under six price schedules, top-1 cap, 30 targets per board. Schedules: price of raising task j by d is d (points), d/sd_j (task standard deviations), d/(1 - x_tj) (fraction of the target's headroom), and each squared (convex). Marker = geometric mean over targets of depth_rule/depth_mean; grey line spans the six schedules; a pale marker means the 95% family-cluster interval of the log ratio contains 0. What to see: median, quartiles, Copeland and Borda stay below 1 in every schedule on HELM and BBH; plurality is dearer than the mean on OLLB sub-tasks (up to about 8 times in convex headroom, drawn at the edge of the axis), the median is dearer on the six benchmarks under sd and headroom units, and the geometric mean sits near 1 and flips. Source: `tables/R2c_units_depth_ratio.csv`.
- `figures/figA_feasible_m.pdf` (C4, selection check R4b): share of (subset, target) cases for which first place is feasible, against m, per rule, at B = 0.5, 1, 2 sd, for HELM and OLLB sub-tasks. The breadth ratios of Fig. 3 use only cases feasible under both rules; the figure shows that feasibility itself changes with m (rising on OLLB sub-tasks at tight B, roughly flat on HELM except for min and the 25th percentile), so Fig. 3 slopes can be affected by selection; the slopes that impute infeasible cells at fraction 1 are in `verdicts.md` R4b. Source: `tables/R4b_feasible_share.csv`.

## Not yet drawn

1. Per-case table (left to the released data).
2. Price map (`T10_price_map.csv`) and calibrated per-benchmark caps (`R6_calibrated_caps.csv`) as tables, if `story-repo` or `report` wants them: say which rows.

## Table A `tables/tableA_all_rules.tex` (appendix B): all 13 rules on the four boards

Claim: the price of first place, in tasks and in points, for every rule of the study, including the four that the main text does not show (harmonic and quadratic mean, max, Condorcet winner first). Caption must say: top-1 (best-known) cap; the 30 targets ranked 2-31 by the mean on each board; "feas." = share of the 30 targets for which first place is feasible; K*/m = median breadth as a fraction of the m tasks and D*/m = median depth per task in points (1 point = 0.01 of the score range), both medians over the targets for which first place is feasible; column heads give the board and its number of tasks m; "--" = no target feasible (max: no model can exceed the best score of the board on every task it already leads, so first place under the maximum is out of reach on OLLB sub-tasks and BBH); "n/a" = depth of the quadratic mean is not solved. Source: grids (`grid_*_full*.csv`), via `code/make_tables.py` (T1/T3 are not used: they hold a different set of 9 targets); the four unreported rules agree with `T11_unreported_rules.csv`.

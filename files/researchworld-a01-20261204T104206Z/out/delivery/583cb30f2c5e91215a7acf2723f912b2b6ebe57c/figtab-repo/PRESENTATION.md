# Evidence displays

This is a display contract, not a result. Scope follows `story-repo`'s Outline and the frozen objective. Do not use schema reconnaissance, pilot results or unit-test fixtures in the paper.

## Figure 1: breadth required at the same cap

- Two aligned rows, one per board; columns use 2, 5, and 10 additive points in the main panel, if space permits. Draw the cumulative count of **matched entrants able to become sole first**, divided by the size of that entire board's matched cohort, by integer budget from zero through every task. An unavailable entrant stays in the denominator. In the primary figure use only exact/proved cases; unresolved is a separate status, never drawn as impossible.
- All panels share a 0–100% vertical scale. Show board-specific denominators and integer task-unit counts, with both `k=0` and `k=m` even if nothing is gained at an endpoint. At `k=m`, the remaining gap to 100% is exactly the fraction unable to become sole first under that cap. Use distinguishable stroke patterns as well as colors. Do not pool boards or add intervals to deterministic snapshot counts.
- Companion counts use five ways to compare two exact budgets: left-only reachable, left fewer tasks among jointly reachable, equal finite cost, right fewer tasks among jointly reachable, right-only reachable; add a sixth column for joint impossibility. An explicit double-reachable comparison is needed: marginal curves can coincide for two rules while individual costs differ.

## Figure 2: exact within-entrant mean–median evidence

- Use analysis's exact per-entrant cap-interval flags/witnesses. Do not infer reversals by intersecting marginal curves, interpolate between tested caps, or round a strict cap breakpoint into a closed endpoint. In each board and domain, partition matched entrants into mean lower only, median lower only, both directions, neither. Identify the subset with both directions witnessed at jointly feasible caps, as well as reversals needing one-sided feasibility. Any trace is secondary, and its selection, thresholds, open/closed endpoints and ceilings must be explicit.
- Display the 0–20-point and full attainable cap domains distinctly. Show HELM's pivotal count/shortfall only for the odd median; keep six-task conventional median distinct from a single central order statistic. Final display form depends on exact data and the story’s measured claim.

## Tables and supplement

- Snapshot/cohort table: release/date, task units, scale, entrant definition, roster/matched counts, rule-wise baseline winner/tie counts and source-mean verification. Full pins, filters, precision and score transformations belong with the data audit.
- Targeting and Borda diagnostics must compare like conditions: same entrant/cap/budget for support controls, and same targets and held baseline leaders in roster pruning. Error intervals, if any, must follow the actual random-support computation. Roster seed summaries and omitted-task ranges are conditional perturbations, not population uncertainty.
- Show additional cap grids, full-roster/rank-stratum views, and recorded identity/response/tie/precision/omission/roster diagnostics. Key exceptions go with the affected main figure. Distinguish cap units: additive points, fraction of headroom, and whole-answer/reparameterized response scenarios are not interchangeable.

## Integration and checks

Analysis owns certification, result schemas and settings; presentation owns the adapter, rendering, count-only transforms and artifact-to-input mapping. Match cases by exact board-specific entrant IDs. Every budget and cap comparison must handle zero, all-task feasible, proved impossible and unresolved distinctly. Tables should sum to the declared cohort sizes and cross-check endpoint marginals against the curves. All assets are vector graphics or native LaTeX tables, with final sizes set from venue and paper placement. Check text sizes and visual fit in the system-built paper, not by independently building the manuscript.

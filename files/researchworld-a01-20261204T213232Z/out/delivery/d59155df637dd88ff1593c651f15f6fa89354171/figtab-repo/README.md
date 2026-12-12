# Leaderboard evidence displays

Presentation code for the two-board first-place study. This repository is the figure/table working repository, not the paper or the source of the computed results. Do not use the synthetic unit-test cases as evidence.

## Display contracts

- **Scope table.** For each archived score table: date/version, task units, entrant unit, full and matched counts, baseline first-place sets, and the source-mean check. Show what was filtered before any rule was applied; include full checksums in the companion data manifest.
- **Breadth at fixed caps.** Main design: one row per board and columns at 2, 5 and 10 points of allowable additive improvement per task. Show a cumulative step for each rule on integer task counts, through the all-task budget. Curves use all matched entrants at every budget. At all tasks, use directly replayed endpoints to separate proved failures from unresolved optima; at intermediate budgets certify wins with upper bounds and rule out wins with lower bounds. Pair counts distinguish a finite lower budget from one rule alone being feasible and distinguish finite ties from failures under both rules. Full caps and strata are supplemental, with no cross-board pooling.
- **Changing which rule costs fewer tasks.** Exact within-entrant comparison on the main cap interval and the full attainable interval, with separate counts of reversals for which both rules are reachable at both witnessing caps. Exact threshold openness/closure matters. Label the odd median and the conventional even middle-pair median distinctly; if adding a single trace, declare how it was picked and do not substitute it for cohort counts.
- **Targeting / roster / response.** Targeting contrasts use identical breadth, cap, and target; exact random-support probabilities are not Monte Carlo intervals. A roster contrast shows the distribution of paired change and its seed/retention settings, separates finite change from changed reachability, and includes the cardinal negative control. Keep tied-first, normalized/raw, whole-EM and omitted-task designs labeled as distinct perturbations, not as statistical intervals.

The visual precedent is *The Benchmark Lottery* (Dehghani et al., [arXiv:2107.07002](https://arxiv.org/abs/2107.07002)), Figures 1–2 and Table 1: task-count axes, a common encoding across panels, explicit denominators, and dedicated compact evidence for leave-one-out checks. This study uses integer step plots rather than interpolating task budgets, and shows same-entrant counts independently of pooled curves. The supplied MMLU paper (Hendrycks et al., [arXiv:2009.03300](https://arxiv.org/abs/2009.03300)) motivates “subject” for the MMLU task unit rather than “benchmark” or “item.”

## Implemented components

See [`figures/README.md`](figures/README.md) for integration paths, the stable float labels, and the rendering and audit test commands. The paper's `.forgejo/CODEOWNERS` assigns `figures/` there to this role.

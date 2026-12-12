# Prior work and how the study relates to it

Status of each source: "starter" = in `starter_literature.md` (read as listed there); "searched" = title/abstract/venue confirmed by literature search on 2026-11-25, full text not read by the idea role — the report must not state more about it than below.

| Work | What it does | Relation to this study |
|---|---|---|
| Hendrycks et al. 2020, MMLU (starter) | 57-subject QA benchmark | One of our task suites (via HELM); n=57 tasks |
| Suzgun et al. 2022, BBH (starter) | hard BIG-Bench subset | OLL task; its 24 sub-tasks give a larger n |
| Liang et al. 2022, HELM (starter) | evaluation framework; mean win rate aggregation | Data source; its mean win rate is our Borda-type rule |
| Dehghani et al. 2021, Benchmark Lottery (starter) | task choice changes relative comparisons | We vary the *model's* scores on chosen tasks, not the task set; same message that aggregation is not neutral |
| Lanctot et al. 2023, social choice for agent evaluation (starter) | voting theory for multi-task evaluation | Source of the benchmark = election analogy; they study properties of rules, not cost of manipulation |
| Singh et al. 2025, Leaderboard Illusion (starter) | strategic practices on Chatbot Arena | Closest in motivation (strategic developers); different leaderboard type (pairwise votes) and no per-rule cost |
| Zhou et al. 2023; Yang et al. 2023 (starter) | benchmark leakage / contamination | Targeted data inclusion is the mechanism we price; we do not measure contamination |
| Chen et al. 2026, Leaderboard Incentives (starter) | game-theoretic model of strategic post-training | Equilibrium theory with competing developers; we give single-developer, data-driven cost on real leaderboards with exact solvers. Complementary |
| Gao et al., lm-evaluation-harness (starter) | evaluation framework | Source of OLL task definitions |
| Brandt et al. 2016, Handbook of Computational Social Choice (starter) | reference | Background for voting rules, bribery, margin of victory |
| Faliszewski, Hemaspaandra, Hemaspaandra 2009, "How hard is bribery in elections?" JAIR 35 (searched) | complexity of making a candidate win by paying voters | Formal ancestor: our problem is bribery with costs set by score gaps |
| Elkind, Faliszewski, Slinko 2009, "Swap bribery", SAGT (searched) | swap/shift bribery with per-voter prices | Shift bribery = our ordinal-rule problem when the price of a shift is the score gap; the paper must state this equivalence only for the rank-shift view |
| Xia 2012, "Computing the margin of victory for various voting rules", EC (searched) | minimal ballot changes that alter the winner | Margin of victory analogue; ours is a cost-weighted, one-voter-target margin |
| Zhang & Hardt 2024, "Inherent trade-offs between diversity and stability in multi-task benchmarks" (searched; arXiv 2405.01719) | cardinal vs ordinal benchmarks, Arrow, stability to task changes | Closest on the benchmark-as-election view; they study sensitivity of rankings to task-set changes, we study cost of targeted score changes |
| Rofin et al. 2023, "Vote'n'Rank", EACL (searched) | social-choice rules for benchmark ranking | Alternative aggregation rules we include (Borda, Copeland) |

## What the paper must say about novelty
Not claimed: that aggregation affects rankings (known), that benchmark = election (known), that strategic training exists (known). Claimed: a cost-of-first-place defined in score units with breadth–depth frontier, exact for mean/power-mean/quantile rules and by ILP for ordinal rules, measured on two public leaderboards with realistic caps and uncertainty, and the finding on when ordinal rules are cheaper or dearer to target than the mean (to be confirmed or refuted by results).

## Not to be searched
The published paper on this exact question and anything citing it (objective, `deliverable.md`). The idea role searched only on shift bribery, margin of victory, social-choice benchmarking, leaderboard incentives, and goodhart/contamination; no hit was the excluded paper as far as titles and abstracts show.
Author lists marked 'others' are abbreviated by the idea role (full lists not verified); report must complete them from the sources before delivery.

## Added after the idea review (rev 2)
- **MCDM sensitivity analysis** (weighted-sum / weighted-product models): the minimum change of one criterion value that reverses a ranking is the single-rival, uncapped case of our cardinal CFP (mean = WSM, geometric mean = WPM). The idea-review role recalled Triantaphyllou and Sanchez (1997) from memory; two idea-role searches (2026-11-25) did not surface that paper, so it is **unverified and must not be cited until the report role finds and reads the source**. The paper says the cardinal closed forms are a restatement of this line with quantile/power families and caps, and puts its weight elsewhere (ordinal rules with endogenous rivals, calibrated caps, empirical conditions).
- **Bribery variants with distance/cost structure** (frugal / local-distance-constrained bribery, reported by the idea-review role from title/abstract search): not verified by the idea role; cite only after the report role confirms the sources.
- Single-developer, static-competitor cost is not a special case of the equilibrium analysis of Chen et al. 2026: the paper says so in one sentence and states no more of that work than the starter list does.
- Results of Rofin et al. 2023 and Zhang & Hardt 2024 are described only as far as their abstracts.

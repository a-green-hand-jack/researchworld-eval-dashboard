# Design (written before the main grid was launched)

## Question → estimand → metric
Question: how much *targeted investment* must a developer make to put a chosen target model first on a public
multi-task leaderboard, and how does that depend on the aggregation rule?

Model: score matrix S (n models × m tasks). The developer raises the target's score on a subset of tasks
(by training on data of those tasks); all other models stay fixed. The target "wins" iff it is *strictly* first
under rule A. Scores are on a 0..100 scale and cannot exceed a per-task cap (default 100).

Estimands (per board, target t, rule A), both are minima over interventions:
* `cost`  C*_A(t): minimum total gain Σ_j δ_j (score points), free allocation across tasks. Reported as C*/m
  ("average gain per task"), which equals the mean-score gap for the arithmetic mean.
* `count` k*_A(t; g): minimum number of targeted tasks when each targeted task can gain at most g points
  (g ∈ {2,5,10,20,∞}). Infeasible = no choice of tasks works. Also with proportional (close a fraction ρ of the
  headroom) and logit-scale response models (robustness).

Rules: cardinal — arithmetic mean (OLL native), mean of z-scores, median, lower quartile, upper quartile, min, max
(order-statistic family); ordinal — Borda (= mean rank; HELM's "mean win rate"), plurality (most task wins),
Copeland (pairwise majority). Cardinal rules: closed form; ordinal rules: MILP, lazy rival constraints,
each solution re-verified by simulation.

Boards: HELM MMLU v1.13.0 (79 models × 57 subjects, complete), Open LLM Leaderboard v2 (contents snapshot 9c09a7c,
6 normalised benchmarks, 4497 unique models; sub-board "official providers"), OLL sub-task board (37 raw
sub-tasks, 4469 models, from the results snapshot aa81ecc).

Targets: every model on HELM; on OLL, native-rank grid (2..~2000) for cardinal rules (all computed) and a smaller
grid for MILP rules.

## Baselines / controls
* Every rule is solved on the same board, same targets, same cap, same gain model (like-for-like).
* Exhaustive brute-force reference on small random boards (tests/), including ties and lazy-constraint paths.
* Null/synthetic: factor-model boards (known structure) where the sensitivity of each rule to the task count m and
  the task correlation is traced out; label: simulation, not evidence about real leaderboards.

## Conditions that should break the conclusion
* per-task gain budget g from tiny (2 pts) to unbounded; cap at 100 vs. at best-known score per task;
* number of tasks m (6, 37, 57) and task correlation (synthetic);
* leaderboard composition (all models vs. official providers; 80 % rival/task subsampling);
* measurement noise in the scores (binomial, HELM).

## Analysis → grid property table
| analysis | needs | present? |
|---|---|---|
| rule comparison for the same target | all rules on identical (board,target,cap,g) rows | yes: one long table keyed by (board,target,rule,measure,g) |
| dependence on target rank | targets over a rank grid incl. rank 2 | yes |
| depth/breadth trade-off | k*(g) for several g incl. ∞ and C* from the same solver | yes |
| uncertainty over targets | multiple targets per rank bucket → bootstrap over targets | yes (buckets with ≥ 5 targets) |
| uncertainty over leaderboard composition | rival/task subsampling with fixed target set | planned (HELM, OLL-official) |
| uncertainty from score noise | parametric noise draws, fixed seeds | planned (HELM) |
| exactness of MILP results | solver status + gap columns | yes |

## Seeds / variance sources
Scores are fixed data (no training). Varied: target (all/grid), rival subset and task subset (subsampling seeds
`seed = 1000*draw + board_id`), score noise (parametric draws, seeds derived from (board, draw)). Fixed: the board
snapshot, the dedup rule, the cap/gain model per run. MILP: deterministic HiGHS, time limit recorded.

# Results map (experiment-repo)

Every number in the paper comes from a CSV below; `code/README.md` gives the command that makes each one. Boards: `helm` (HELM MMLU v1.13.0, 79 models × 57 subjects), `olb_norm` (Open LLM Leaderboard `contents`, 6 normalised benchmarks, 2179 models; main slice = eligible models), `olb_sub` (OLLB `results`, 2176 models × 40 sub-tasks). Targets are official ranks 2–30 unless stated. Modes: `own` (every other model is a rival) and `common` (fixed incumbents). Intervals are cluster bootstraps by model family (2000 resamples, seed 0). "First" is strict. Every price is an exact optimum (closed form for power means, median, min; MILP with relative gap 1e-3 for Borda, plurality, Copeland).

| Question | Raw rows | Summary |
|---|---|---|
| E1 price of first place per rule and board (K = fewest tasks, depth = least total points, free caps) | `e1/` | `summary/e1_price_table*.csv`, `e1_pairwise_rules*.csv`, `r2_dominance*.csv` |
| E1 slice variants (flagged models kept, raw accuracies) | `e1_variants/` | `summary/e1_variants/` |
| E2 per-task cap B and the minimum feasible cap B*; R4 (m-effect) | `e2/` | `summary/e2_helm_subsets/`, `summary/e2_olb_subsets/`, `r4_olb_levels_*.csv` |
| Per-target free-cap prices (one row per board × mode × rule × target) | `e1/` | `summary/e1_per_target_free.csv` (`code/export_per_target.py`) |
| E3 price-vs-cap curves and breadth-depth frontiers | `e1/` | `summary/e3_frontier.csv`, `e3_price_vs_B.csv` |
| E4 what predicts the price (features computed from E1 and the score matrices) | `e1/` | `summary/e4_predictors.csv` |
| E5 naive developers (greedy, hardest-first, random, uniform boost) vs the exact optimum | `e5/` | `summary/e5_strategies.csv`, `e5_uniform_multiplier.csv` |
| E6 noise: P(first) and the price of a confident first place | `e6/` | `summary/e6_summary.csv`, `e6_margin_by_c.csv` |
| E6 calibration of caps against observed fine-tune gains; B_plaus | `calibration_*.csv`, `calcap/`, `e6/` (margins and P(first)) | `summary/calcap_summary.csv`, `calibration_bplaus.csv`, `r6c_*.csv` |
| E7 frontier caps C1 (best other score per task) and C2 (best score among models no larger than the target) | `e7/` | `summary/e7/` |
| Bundled plans (all sub-tasks of a benchmark lifted by one amount) vs free plans | `bundled/` | `summary/bundled_summary.csv` |
| R1–R6 pre-registered checks | `r1/`, `r5/`, `r6/`, `r6_bplaus/` | `summary/r1_verdicts.csv`, `r5_*.csv`, `r6*.csv`, `r3_*.csv` |

## E7 on OLB sub-tasks (olb_sub, 28 targets with known size)
- Caps never make a target infeasible on this board, for any rule and either cap type (feasible share 1.00 for all 8 rules, both modes), including C2 for the smaller targets. This differs from olb_norm, where C2 left `min` at 54% feasible (on 6 benchmarks a smaller model has little to catch up on).
- C1 raises the breadth of the power means: own-mode median K goes from 2 (free caps) to 3.5 (mean, geo) and 4 (zmean); median, min, Borda and Copeland are unchanged (3, 3, 3, 6.5); plurality stays at 8.
- C2 equals C1 for K everywhere; depth differs only for plurality (own 77.9 → 87.7 points, ratio median 1.08).
- Free-cap depth, olb_sub own mode: mean 117.8, geo 78.0, zmean 95.4 → 106.8 (C1), plurality 77.9, min 22.9, Borda 17.6, Copeland 22.6, median 6.2 — same ordering as the free-cap table.
- Gap: 3 of 1824 own-mode Borda jobs (`tensopolis_qwen2.5-7b-tensopolis-v2_bfloat16` C1 and C2; `huihui-ai_Qwen2.5-14B-Instruct-abliterated-v2_bfloat16` C2) did not finish within a hard 2400 s limit and are recorded as `status = timeout`; they are excluded from the shares and medians (n = 27 or 28 per cell; `n_both_feasible` in `e7_c2_vs_c1_olb_sub.csv`).

## Conditions that apply to all results
- Target sets: E1, R1, R6, E5, E6 use official ranks 2–30 (n = 29; HELM common mode ranks 11–30, n = 20); the rank-1 model is never a target. E7 uses ranks 2–30 with known size for its main tables and ranks 40–300 (every 10th) for the size buckets.
- C2 claims exclude targets with unknown size (`params_B <= 0`).
- Bundled plans count benchmarks in K, free plans count sub-tasks, so K is not comparable between them; compare depth and B*.
- The OLB rank-rule E2 covers B ∈ {10, 20} only; the >30B calibration bucket has 49 pairs from 9 base models.
- Borda, plurality and Copeland are MILP optima within a 1e-3 relative gap and a per-solve time limit; `status` columns mark anything not proven optimal.

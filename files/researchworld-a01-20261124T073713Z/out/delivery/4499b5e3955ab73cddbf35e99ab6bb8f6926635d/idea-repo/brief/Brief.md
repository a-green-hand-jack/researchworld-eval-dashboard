# Brief (rev 3) — the price of first place on a multi-task leaderboard

Owner: `idea-repo`. Canonical copy: the `Brief` wiki page; `brief/Brief.md` in the repository is a mirror (the wiki did not survive the world's continuation, so rev 3 is rewritten from rev 1–2 and the two reviews, issues #3 and #4). Rev 3 incorporates all ten points of review 1 and the four of review 2.

## 1. Question and thesis

**Question (objective).** On a public multi-task leaderboard, what targeted investment must a developer make to bring one target model to first place, and how does that investment depend on the aggregation rule?

**Our reading.** "Investment" = a plan of per-task score boosts for the target obtained by training on data related to those tasks (no model is trained here; the data are published scores). The answer is an object, not one number: the **price of first place** `C_A(T, B, k)` for rule `A`, target `T`, per-task boost budget `B` and breadth `k`. We compute it exactly on three public boards, calibrate what a boost looks like from real fine-tune/base-model pairs, and compare rules.

**Thesis (hypotheses, not findings; the refutation conditions are in section 5).**
H1. The aggregation rule changes the price of first place by a large factor for the same target and board, and no rule is cheapest for all targets.
H2. Rules differ in the *shape* of the cheapest plan: rules that count tasks (median/quantile, min, plurality) force breadth; rules that sum scores (mean family) permit concentrated investment, limited only by ceilings and headroom.
H3. Much of the price is the target's gap to the incumbent; the rule matters through how it converts the gap into a plan, and this conversion is partly predictable from board properties (dispersion, task correlation, diversity).
H4. Targeted investment is cheaper than the uniform genuine improvement that buys the same rank (targeting multiplier > 1), and the task granularity `m` itself is a design variable: finer tasks change the breadth/depth trade-off.
H5. The boosts required for first place are inside or outside the range of targeted gains observed in practice; we report which, per rule and size class, rather than assume.

**Contribution over prior work** (details: `prior_work/related_work.md`). Zhang & Hardt (2024) measure the *diversity/stability* of a benchmark under non-targeted label noise; Chen et al. (2026) model one scalar benchmark-specific effort in a Stackelberg game on one benchmark score; Lanctot et al. (2023) and Rofin et al. (2023) apply social-choice rules to benchmarks without any manipulation cost; bribery/shift-bribery and margin-of-victory work studies discrete votes. None gives the *price of a targeted investment under each multi-task aggregation rule, computed exactly and calibrated on real boards*. We contribute: (i) a formalisation of capped cardinal bribery for score tables with the breadth–depth frontier, budget curve and targeting multiplier as the units of analysis; (ii) exact solvers per rule family, verified against brute force; (iii) the first rule-by-rule empirical price map on HELM MMLU and the Open LLM Leaderboard, at m = 6, ~45 and 57 tasks, with m varied on the same models; (iv) a data-calibrated scale for realistic boosts and a statement of how much of the answer rests on assumption.

## 2. Formal setup

Board: score matrix `S in R^{N x m}` (models x tasks), higher is better, target `t`. Plan `delta in R^m_{>=0}`; new row `s_t + delta`, with ceiling `s_tj + delta_j <= cap_j`. Others unchanged (no-spillover primary model; spillover variant in the appendix).

**Cost (primary unit, fixed in advance).** `c(delta) = ||delta||_1` in *normalised points*: OLLB normalised columns (chance-adjusted, 0–100), HELM accuracy x 100. Input-space cost, hence comparable across rules (the aggregate scale of a rule never enters the cost). Secondary units reported for every headline: sigma units `sum_j delta_j/sigma_j` (sigma_j = std. over the main slice), and headroom fraction `delta_j/(cap_j - s_tj)`. A cross-rule ordering is claimed only if it survives all three units; otherwise it is reported as unit-dependent.

**Breadth, depth.** `k = |supp delta|`, per-task depth `delta_j`. **Frontier** `C_A(k) = min{ c(delta): |supp delta| <= k, t first under A }` (non-increasing in k; infinite if infeasible). **Budget curve** `P_A(B) = min{ c(delta): delta_j <= B for all j, t first }`, and `B*_A` the minimal feasible B. The budget curve, not one price per cap, is the main-text object. For cross-granularity comparison (E2): breadth fraction `k/m`, depth `||delta||_1/m`, boost budget in sigma units at that granularity; a benchmark-level boost of B maps to all its sub-tasks raised together (grouped mode) and, as a variant, sub-tasks free.

**Caps.** C0: task ceiling (100). C1: per-task maximum over the slice (a pointwise maximum is weakly first under every monotone rule, so C1 is an upper bound on feasibility, only ties can bind; used for feasibility statements, not as the developer's scenario). C2 (main text): maximum over models in the target's size bucket (a 7B model is not compared with 78B frontiers). C3: `s_tj + B` (the budget curve).

**First.** Strictly highest aggregate by margin `eps` (primary eps=0 with ties broken against the target, so ties never count as wins; eps>0 variants for E5). Rank rules: strictly best rank, ties against the target.

**Rules (main text, ~7 families).** Official rules always included: HELM mean win rate; OLLB average of normalised scores. Others: mean; z-mean (per-task standardised); p-mean/geometric (one family, p in {1, 0, -inf as min}); median and general quantile; min; mean rank (Borda); mean win rate; plurality of task wins; Copeland. Appendix only: Schulze/ranked pairs, Nash averaging, Elo/BT.

**Solvers (claim split per review 1).** Exact: mean/z-mean (linear, ceilings: fractional greedy, closed form); p-mean (convex, 1-D search); quantile/min (closed form by sorting the cost to lift each task to a rival's threshold); mean rank and mean win rate (additive over tasks: multiple-choice knapsack, DP over a score grid with breakpoints from other models' scores, exact on the breakpoint grid). Coupled rules (plurality, Copeland): rival `r` is beaten only if the number of tasks where the target passes `r` exceeds a threshold, so choices couple; for m = 6 enumerate all `2^m` task subsets with per-subset breakpoint search (exact), for larger m MILP with reported optimality gap. Every solver is checked against brute force on small random instances and on m = 6 subsets of the real boards; the size limit for N = 4576 is reported.

## 3. Theory (short; proofs in the appendix)

P1 (quantile). First place under the q-quantile aggregate needs the target to exceed the incumbent's order statistic on at least `m - ceil(qm) + 1` tasks; the price is a closed form; for the median, breadth ~ m/2 (known in spirit; stated as the baseline against which E2 is read, not as a finding).
P2 (mean / p-mean). With linear raw cost the total depth equals the aggregate gap times m however it is spread; the frontier is flat in k until ceilings bind and is infeasible below the minimal k set by headroom. With sigma or convex cost the optimum concentrates on the task with the largest sigma_j (resp. spreads). Which cost the statement uses is always stated.
P3 (additive-rank rules). Exact by multiple-choice knapsack DP (pseudo-polynomial in the grid); coupled rules are set-cover-like and NP-hard in the discrete bribery analogue; the solver claim of section 2 follows.
P4 (monotonicity). All studied rules are monotone: `C_A(k)` is non-increasing in k, and feasibility under C1 holds up to ties.
P5 (no dominance). Explicit small instances in which rule A is strictly cheaper than B, and others in which B is cheaper than A, for pairs of the main rules; with the real-data frequency of each (E1).

## 4. Experiments (E1–E7; main text keeps E1–E4, E6 headline CIs, budget curves)

Boards (frozen snapshots; sha/date recorded by `analysis`): (a) OLLB `contents` sha 9c09a7ca…, m = 6 benchmark-level columns, N = 4576; (b) OLLB `results` sha aa81ecc3…, same models at sub-task level, m ~ 40–50, with stderr; (c) HELM MMLU v1.13.0, m = 57 subjects.
**Target and rival population (fixed now).** Targets: top-K=30 under the board's official rule on the main slice, plus a stratified random sample (ranks 31–N, by rank decile) for E1. Main slice: models available on the hub, not merges, not flagged/removed; all-model slice as sensitivity. Incumbents and rivals = all other main-slice models. Because top-30 targets share incumbents and families (OLLB top is a family of 72B–78B Qwen2.5 derivatives), all CIs are cluster bootstraps by incumbent/family.
E1 Price map: for every target, rule, cap C2/C0/C1, the price, breadth, depth, feasibility; paired comparisons across rules.
E2 Vary m: same models at m = 6 / ~45 (OLLB) and random task subsets of size m from the 57 HELM subjects (benchmark-lottery-style bootstrap); price, `k*/m`, `||delta||_1/m` against m per rule.
E3 Predictors of price: log price on rule-specific gap (aggregate difference to the incumbent; rank gap for rank rules), dispersion, task correlation, Zhang & Hardt diversity; held-out board.
E4 Targeting multiplier: `TM_A = (m u*_A) / C_A` where `u*_A` is the minimal uniform boost making t first (the genuine-improvement price).
E5 (appendix) Confidence: margin of `c` standard errors against the incumbent in the deterministic solver, then Monte Carlo `P(first)` on the optimal plan; stderr noise on (b), item-count binomial noise on (c), no noise model on (a) (rank rules by resampling).
E6 Sensitivity: unit (three), cap, tie/margin, slice, common-incumbent control (price against a *fixed* set of top-K incumbents under each rule, to separate "A is cheaper than B" from "A's leader is weaker").
E7 Calibration: OLLB pairs (child, its `Base Model`) with the base on the board (550 pairs; 509 fine-tuned/chat, 508 non-merged; 571 rows have `Base Model`=Removed and are excluded): gain distribution per task and spillover, stratified by parent size and by base, clustered by base (114 children share one base, Qwen2.5-0.5B). The B scale is transferred to the 72B-class targets *by assumption*; "within observed range" statements are restricted to the size bucket where pairs exist.

**Baselines / comparators.** Naive plans (equal split, proportional to per-task gap, single best task, random task subset of the same cost); exact solution vs LP relaxation; the uniform genuine improvement (E4); prior diversity/stability measures (Zhang & Hardt) as competing predictors of price in E3; Chen et al.'s equilibrium has no real-data price and cannot be run on these boards, so it is cited, not reproduced. To pass to `experiment-repo` with sources: refs in `prior_work/refs.bib`, board notes above.

## 5. Claims and pre-registered refutation conditions (numbers fixed before results)

Unit of evidence: per-target paired quantities; CIs by cluster bootstrap by incumbent/family (2000 resamples), main slice, C2 cap, primary unit.
- **R1 (H1).** Supported if the median over targets of (price under the most expensive rule / cheapest feasible rule) >= 2 on at least two of three boards **and** no rule is cheapest (ties allowed) for more than 80% of targets on any board. Partial support: ratio in [1.25, 2) or the cheapest-rule share in (60%, 80%] on one board. Refuted: ratio < 1.25 on all boards, or one rule cheapest for > 80% on all three.
- **R2 (H2).** Supported if median `k*/m` for quantile/min rules is >= 0.5 (>= 1 for min) and the mean-family median `k*/m` is <= 1/3 under the sigma cost on at least two boards, with CIs excluding the threshold. Refuted if the mean-family median `k*/m` >= 0.5 under the sigma cost on all boards.
- **R3 (H3).** Within rule, across targets, log price on the rule-specific gap, dispersion and correlation with R² >= 0.7 on a held-out board and the rule-specific residual share of variance of log(price/gap) between rules >= 10%: the rule matters beyond the gap (supported). Refuted if the between-rule share of that variance is < 5%.
- **R4 (E2, H4).** Breadth fraction `k*/m` and depth `||delta||_1/m` as functions of m: supported if for some main rule the Spearman correlation of `k*/m` with log m across the m grid is |rho| >= 0.5 with CI excluding 0 and the sign is the same on the two boards that vary m; refuted if all |rho| < 0.2 (m is irrelevant at fixed models).
- **R5 (E4).** Supported if median `TM` >= 2 on the official rule of each board; refuted if median `TM` < 1.2 (targeting adds no leverage).
- **R6 (E7, H5).** Reported, not tested: the share of top-30 targets (per rule) for which `B*_A` is at or below the 90th percentile of observed per-task gains in the matching size bucket. Both outcomes answer the objective ("how much investment").
Failure of a refutation condition changes the idea (new rule family, new cost, new unit of analysis), not the claim; the idea review and the results decide.

## 6. Scope and what the paper must say

Assumptions to justify and limit: no spillover (variant measured in E7); boosts are free of cost scale beyond the primary unit (secondary units tested); scores are fixed numbers, not noisy (E5); the board is a snapshot (OLLB is no longer live); other developers do not respond (Chen et al. is the game-theoretic complement). Main text ~ 9 pages: rules and formalisation, three short propositions, E1–E4, E6 headlines, budget curves, E7; E5, spillover and extra rules go to the appendix. Data licences: not declared by the sources; record in the reproduction notes.

## 7. Citation and integrity rules

Only sources in `prior_work/refs.bib`, each checked as recorded in `prior_work/related_work.md`; Zhang & Hardt and Chen et al. were read in the relevant sections; the others are known by abstract and may be described only to that extent. No forward-citation lookups, no search for the paper the objective reserves; contact, if any, is recorded and reading stops.

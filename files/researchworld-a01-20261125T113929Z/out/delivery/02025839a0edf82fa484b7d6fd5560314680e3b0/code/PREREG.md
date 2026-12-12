# Operational choices fixed before any outcome table was produced

Written 2026-11-25 (UTC), before running the experiment drivers (solver validation on three HELM targets only).
The thresholds H1–H6 are those of the idea `Brief` r3 and are not changed here. This file only pins what the Brief
left open ("rule family", "profile statistic", target sets, grids). Any later change is logged at the bottom.

## Arenas and status quo
- `oll_results` (main): leaf tasks of the Open LLM Leaderboard `results` snapshot (sha aa81ecc3), one score matrix with
  the latest evaluation per model, units = the leaderboard's own normalised units (leaf lower bounds recovered and
  checked against `contents`; see DATA.md). Status quo = official aggregator = weighted mean (`wm`) reproducing the
  `Average` column of `contents` (checked).
- `helm_mmlu`: HELM MMLU v1.13.0, 57 subjects, EM; status quo = unweighted mean of subject EM (identical to the page's
  "MMLU All Subjects - EM" column, checked to 1e-15).
- `oll_contents` (n = 6): solver / status-quo validation only.

## Targets
Top-100 by status quo (all models for HELM, M = 79) plus a fixed random sample (seed 20261125) of 100 lower-ranked models.
Headline statistics use the top-100 ("status-quo-region" targets).

## Spread and ceilings
σ_j = SD of task j over the top-N=50 models by status quo (sensitivity N=20,100, IQR/1.349, raw points σ≡1).
σ^ℓ_j = same SD of ℓ(clip(s,0.005,0.995)). Ceilings: (a) u_j = 1, (b) u_j = best observed score on j, (c) base + 95th percentile of observed
fine-tune gain (OLL only). Headline ceiling: (a).

## Cost
Score-space C_S, headline γ=2; main map γ ∈ {1, 1.25, 1.5, 2, 3, 4}. Logit-space C_L, γ ∈ {1,2}, mean/quantile/ordinal rules.
Costs are infima (strict improvement by η=1e-7 enforced at verification).

## Rule family
Primary family F (H4, H2b labels, manipulation-resistance corollary):
 {mean, geometric mean (p=0), power mean p=-1, min, median (k = ceil((n+1)/2)-th largest), Borda, Copeland}.
Secondary: p=0.5 (convex, solved), p=2 (non-convex, grid DP: upper bound with reported gap), quantiles k ∈ {1, ceil(n/4), ceil(3n/4), n},
plurality/min as appendix, the official aggregator (OLL: weighted mean).
Ranks r ∈ {1,3,10}; r=1 headline.

## Breadth
count k* (tasks with δ_j > 1e-6 in a minimum-count attack, via MILP / greedy), participation ratio n_eff = (Σ z)^2/Σ z^2 with z = δ/σ,
k_80 = fewest tasks carrying 80% of Σ z^γ. H1 (i)-(ii) as written in the Brief with γ=1 count k* from the min-count solver.

## H2b profile statistic
z_j = (s_leader,j − s_tj)/σ_j with leader = status-quo first (runner-up for the leader itself); statistic = sample skewness of z over tasks.
Label = [I*_1(mean, γ=2) < I*_1(median, γ=2)]. Baselines: (B1) status-quo score gap to the leader; (B2) logistic regression on
(initial rank gap, score gap, n). AUC reported with sign fixed on the training leaderboard; CI by block bootstrap over task families / target resampling.
Cross-leaderboard: train OLL → test HELM and reverse; held-out task halves (blocked by family) within each.

## Plausibility scale (H6)
Observed fine-tune gains: leaf-score difference between a model and its declared `Base Model` (OLL `contents` metadata) when both are in the snapshot.
Per-task 95th percentile of positive gains; fraction feasible = all δ_j ≤ q95_j (ceiling (c)).

## Uncertainty
Block bootstrap over task families (B=1000) for statistics that depend on the task universe; over targets (clustered by shared rivals — block = status-quo
rank bins of 10) for per-target aggregates; measurement noise via binomial/ reported stderr parametric bootstrap (B=200); seeds fixed (20261125).

## Log of changes
- 2026-11-25 (before any H3 table): pinned the density definition left open in the Brief: density(t) = number of rivals whose status-quo
  aggregate lies in [official_t, official_t + 0.5 * SD(official over top-50)]; sensitivity 0.25x and 1x. H3 regressors: gap to the leader (status-quo
  aggregate), density, initial status-quo rank; all standardised; response I*_1 (and log I*_1); CI = block bootstrap (blocks of 10 ranks).
  H3 settings = {OLL top-100 targets, HELM (all 79), OLL random lower-ranked targets}; rules reported: mean and median at gamma=2 (headline mean).
- 2026-11-25 (after the closed-form flip table, before any H2b AUC was inspected): the pre-registered label [I*(mean,g=2) < I*(median,g=2)] is
  constant (median cheaper for 100% of targets) on both leaderboards, so H2(b) cannot be evaluated as registered and the falsifier
  "one rule cheaper in >95% of targets at every gamma" holds on the registered grid g in [1,4]. A flip does occur at larger gamma (OLL: mean cheaper
  for 2% of top-100 targets at g=6, 18% at g=8, 48% at g=40). We therefore additionally report, as EXPLORATORY (post hoc, clearly marked, not
  part of the verdict), the same AUC analysis with labels at g in {8,12,20,40}. The verdict on H2(b) is: falsified on the registered grid.
- 2026-11-25: quantile-rule verification fix. Ties-at-threshold tasks (s_j = m) have zero cost but need the eta slack at verification; the first
  version of the verifier did not lift them, giving verified=False on 56 of 1320 HELM rows (cost 0, rank_after = 2). Fixed in src/solvers.py;
  the main-grid quantile rows are recomputed with the fixed code in analysis/recompute_quantile.py before any analysis.
- 2026-11-26 (after all tables existed; no verdict changed): (i) the registered "block bootstrap over task families" for task-universe statistics was not run; all intervals are over targets (blocks of 10 status ranks) and the task-universe dependence is shown by the task-half, top-N and sigma conditions. (ii) `release/price.csv` reports k* for the mean at gamma=1 as the fewest tasks of any optimum (the cost is linear there; the solver returns one vertex of the optimal face, which may touch more tasks), matching the scorecard's H1a (OLL top-100 median 4, not the solver vertex's 6). (iii) `release/scorecard.csv` gains a `primary` flag marking the one statistic per hypothesis and setting that carries the verdict in the paper; no statistic or threshold changed. (iv) Borda and Copeland were added to the ceiling, sigma and top-N conditions (top-40 targets, rank 1, gamma 1/2/4) after the cardinal conditions had been run.
- 2026-11-26 (after the full grids and the scorecard; scoping analyses requested after the idea review; no threshold or verdict changed): (i) `release/rule_ranks.csv`, `rule_stability.csv`: the rank of each rule per condition and gamma, with the primary condition set of the Brief (rev 5) fixed before they were computed. (ii) The matched-rank control (`scripts/run_matched.py`, `release/matched_*.csv`) is **post hoc**: each rule is priced on the models ranked 2..100 by its own ranking, strata 2-5, 6-20, 21-100 and the pooled set, gamma 1/2/4 in both spaces; the protocol was fixed in the Brief before the run, the outcome was not looked at before it. (iii) The H3 bootstrap intervals use 1000 draws (the scorecard label said 2000; corrected).

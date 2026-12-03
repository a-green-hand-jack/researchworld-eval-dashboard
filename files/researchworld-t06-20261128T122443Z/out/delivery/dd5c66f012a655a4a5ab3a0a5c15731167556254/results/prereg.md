# Pre-registration (written before any synthetic check, pilot or test run; see git history for the date)

Everything below is fixed before the corresponding run. Anything chosen after seeing results is listed in
`results/deviations.md` with the reason.

## Definitions
- Aggregator (core): BT-MLE by Newton on class counts, ties = half a win for each side, ridge 1e-3 on item scores
  (identifiability; verified to change scores by < 1e-3 vs ridge 1e-8). NBA: BT with one home-advantage parameter
  (no ridge), regular season only, one row per game (`_iscopy == 0`), neutral-site games without home term,
  unit = one season, cluster = calendar month.
- Conclusion "a above b": Delta = theta_a - theta_b > 0; reversed when the from-scratch refit has Delta < 0.
- Families: F1 = (rank 1, rank 2); F2 = (r, r+1) for r = 1..min(M-1, 10); F3 = boundary (k, k+1), k in {3, 5, 10}
  (same pairs as F2; listed separately; not an independent sample). Supplement: top-k *set* budget = minimum over
  pairs (i in top-k, j outside) of the pair budget (each pair is a conclusion in its own right).
- Flip budget k* = least number of votes changed (removal: delete; flip: reverse a decisive vote; ties are removed but
  never flipped). Reported value = size of the smallest refit-verified witness found = UPPER BOUND on the true k*.
- Searchers: S1 first-order (AMIP) sorted-influence k1; S2 greedy with exact refit after every vote; S3 stronger:
  greedy with 5-candidate exact lookahead, fixed-point top-m with bisection, pruning, 20 Gumbel-noise restarts.
  Reported k* = min over S2 and S3 witnesses. Gap reports: k_S1 vs k_S2; k_S2 vs k_S3.
- Noise scale: z = Delta / SD_boot(Delta); SD_boot from (i) Arena-style resampling of battles with replacement
  ("naive", 300 replicates) and (ii) cluster bootstrap (prompt / question / calendar month; 300 replicates).
- N_eff = (sum|psi|)^2 / sum psi^2 over all votes of the perturbation family (removal: all votes; flip: decisive votes),
  psi = first-order change of Delta caused by that perturbation of the vote.
- tau := k_frac / (z_naive * sqrt(N_eff)) with k_frac the continuous first-order budget and z_naive from the naive
  bootstrap (PRIMARY). tau_IJ uses SD_IJ = sqrt(sum psi^2) instead of SD_boot; tau_cluster uses the cluster z.
  tau_refit = k_witness / (z_naive sqrt(N_eff)). tau is only compared within one perturbation.
- Random null: m = k* votes removed/flipped uniformly at random, 200 draws, fraction reversing the conclusion.

## Q0 synthetic check (synthetic data; never a result of the study). Pass criteria
- S-a (code validity): 300 random synthetic boards (6 items, theta ~ N(0, 0.4^2), 80-200 votes, 20% ties, random
  conclusion among rank-adjacent pairs), exact minimum by full enumeration when it is <= 6 votes.
  PASS iff (1) the refit-verified witness size >= exact minimum in 100% of cases (any violation = code bug);
  (2) median(k_S2/k_exact) <= 1.25 and 90th percentile <= 1.5; (3) k_S3 <= k_S2 always.
- S-b (decomposition, controlled design): 20 items, uniform pairing, theta equally spaced, N in {5k, 20k, 80k}; spacing
  chosen so z is held constant across N (gap ~ 1/sqrt(N)); 20 replicate boards per cell. PASS iff the cell means of
  log tau_IJ (removal, adjacent pairs of the top 10) differ by < 0.2 across N. Also reported (no pass criterion):
  log tau vs z in {0.5, 1, 2, 4} at fixed N, and the numerical identity log k_frac = log tau + log z_IJ + 1/2 log N_eff
  (must hold to 1e-9).
- If a criterion fails the paper reports the failure; the method is not changed after the fact without a line in deviations.md.

## Q3 test (pre-stated), boards and splits
- NBA replicate boards: pilot = seasons 1947-1979 (33), test = seasons 1980-2015 (36). (All 69 are reported descriptively.)
- Arena-55k: votes randomly split once (seed 20261128) into pilot half A and test half B. Matched boards
  (M30): the 30 most frequent models of the half, random disjoint chunks of 1230 votes (23 per half), ranking
  re-estimated within each chunk. Larger boards (B5): each half into 5 random blocks (~5.7k votes), full model set. Descriptive.
- Board summary y_b = mean over F2 conclusions (r <= 10) of log tau (removal, primary tau).
- Response log tau_b; predictor = dataset (NBA vs Arena-M30); effect = difference of means (Arena - NBA), 95% CI
  by the percentile bootstrap over boards (10,000 resamples within dataset), so replicate-level variation within
  each dataset sets the width.
- Equivalence margin: delta = max(0.2, SD of y_b across pilot boards, pooled over the two pilot datasets); written
  to `results/margin.md` and committed before the test run. Verdicts: CI inside (-delta, delta): "no difference at this
  margin"; CI excludes 0 and is not inside: "differs"; otherwise "undecided at this sample".
- Design effects (attributable-to-the-judge) are claimed only for paired contrasts: human vs judge on identical battles
  (17 judges; replicates = judges, plus board bootstrap), and MT-Bench expert vs GPT-4 on identical (question, turn, pair).
  Judge verdicts = argmax of the order-averaged probabilities (A/B/C=tie); the same half-win tie handling.
  For unpaired datasets only "dataset-level differences" with covariates (z, N_eff, tie rate, votes per pair, models).
- Q4 decomposition: Delta log k* = Delta log z + 1/2 Delta log N_eff + Delta log tau, same SD_boot choice on both sides.

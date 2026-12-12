# RULE_CHANGES (post-hoc edits to decision rules; the paper calls these post hoc)

1. 2026-11-22, E1 H1 band, edited after a partial aggregate (70% of reps) was printed.
   * Old rule: every (cell, method) mean coverage within [0.9-3se, 0.9+1/(n_cal+1)+3se] (n_cal=500).
   * Observation: 16/1008 (cell, method) pairs outside, all of them Mondrian (`euc-m`, `ait-m`), all D=5, all on the *conservative* (upper) side (mean cov 0.905-0.908).
   * Reason: the upper bound 1/(n+1) is the marginal-split bound; Mondrian rounds up separately in each of the D groups (group sizes n_g ~ n/D), so the per-group rounding excess adds up to ~E[1/(n_g+1)] ~ D/(n+1).
   * New rule: the original band applies to the 12 non-Mondrian methods; Mondrian methods are judged by the group-wise band [0.9-3se, 0.9+E_g[1/(n_g+1)]+3se] (group sizes of the calibration set in each repetition are not stored; we report the observed range and the approximate upper bound D/(n+1) = 0.01).
   * Old verdict: H1 band violated in 16 tests (all Mondrian, conservative). New verdict (partial data): 0 violations among non-Mondrian methods. To be recomputed on the full data.

2. 2026-11-22 (after E1 aggregates were seen), H2b wording. The design table described H2b as "normalised scores cost no efficiency in homoscedastic cells", while its decision rule ("paired diff log10mass(norm)-log10mass(raw) >= -0.02 in >=80% of het=0 cells") tests the opposite direction, i.e. that normalisation brings *no gain*. The verdict in the paper follows the rule as written (supported for euc, l1, hel, kl; not for ait: 50% of cells) and the text reports the mean change in both directions. No verdict changed by this clarification; the hypothesis label in the paper's verdict table was changed from "no efficiency loss" to "no gain from normalisation".

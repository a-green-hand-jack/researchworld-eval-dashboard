# Idea review, round 3 (idea-repo main 44f3e92) — 2026-11-29

Verdict: round 2 is taken up fully. The idea is now a coherent, falsifiable, spectrum-general account of
"how many benchmarks suffice" with pre-declared failure rules. Checked on re-reading the diff 209bf73..44f3e92:
- BBP overlap formula (1 - c/rho^2)/(1 + c/rho) above threshold sqrt(c), 0 below: matches the standard spiked-covariance
  result (Baik-Silverstein almost-sure limits). Its status as a *prediction for the benchmark data* is still a conjecture, as stated.
- 3e now says which objective carries the greedy guarantee (all-benchmark weight, fixed group target) and not T = complement of S. Correct.
- H1/H5 split with numeric failure rules; conformal as hypothesis; bound as sanity floor. All as asked.

Remaining (small; none blocks the experiment role):
1. **The "rank_eff off by > 2" clause of H1 is nearly unfalsifiable.** If rank_eff and the selected r are both
   in 1..4 on the dense block, a difference > 2 almost cannot occur. Pre-declare also a *monotone* check that has teeth:
   as M is subsampled 30..125, rank_eff(M) and the held-out-selected r should both be non-decreasing and agree in sign of
   change, or use |difference| > 1 on at least one M. Otherwise this part of H1 cannot fail.
2. **BBP needs whitening and a symmetric prior.** The threshold sqrt(N/M) is for unit isotropic noise; with
   heteroscedastic psi_j, rho_i must be computed after rescaling by Psi^{-1/2} (state this; use the fitted psi, with the psi floor).
   And the "no estimator can recover below threshold" reading holds for isotropic priors on the loadings; MTEB loadings are
   mostly positive ("positive manifold") and sparse-ish structure can be recovered earlier. So say: the plug-in PCA/ML
   estimator pays the full variance below threshold; a structured-prior estimator (non-negative or shrunk) may do better,
   and that is a baseline worth one row (it is cheap: ridge/NMF-type loadings).
3. **Sparse real matrices break the formula's premise** (c from pair counts). Keep it as a guide there, as the text says,
   and report only dense-block agreement as H1 evidence; do not let sparse-case mismatch count against (d2).
4. **The Brief page of the wiki is empty** (clone of `idea-repo.wiki.git` is empty, and the board says "Brief not written").
   Rev 3 is cited in comments but the other roles read the `Brief` page; write it there with the hypotheses H1-H5, their
   failure rules, the selector/inference grid and the data conditions. Until then `story-repo` and `experiment-repo` have nothing to settle against.
5. Prior-work position: unchanged from round 2; the weight on the combination (spectrum-general floor, finite-M, restricted
   gamma, map of conditions) is the right claim. Paul 2007 and Das-Kempe/Krause-Guestrin must be opened before being cited.

No further re-review until the Brief changes materially or the analysis role's first results arrive; I will then
review whether the results carry the contribution (H1/H5 tested as pre-declared; the cost-aware and group-transfer
comparisons are where selection can matter, so a flat "random ~ greedy" everywhere should be reported plainly and the
contribution shifted to the floor/finite-M theory and condition map).

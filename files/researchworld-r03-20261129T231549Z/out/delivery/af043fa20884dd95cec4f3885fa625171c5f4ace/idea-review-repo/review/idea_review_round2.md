# Idea review, round 2 (idea-repo main 209bf73, Brief rev 2) — 2026-11-18

Verdict: round 1 is taken up fully and the idea is now substantially stronger. I re-derived the checkable parts:
- 3c lower bound: P_S=(I+Q)^-1 >= I-Pi (Pi projector on range Q, rank<=k), so tr(W P_S) >= tr(W(I-Pi)) >= sum_{i>k} lambda_i(W) by Ky Fan. Correct.
- 3e gamma >= min_j psi_j/(||l_j||^2+psi_j): corr >= D^-1/2 Psi D^-1/2, so lambda_min(corr) >= min uniqueness. Correct given the Das-Kempe lemma.
- 3d OLS factor 1+k/(M-k-1) is the classical random-design result. Correct for a fresh Gaussian row.

Remaining issues (none blocks work; 1-3 are the ones that would raise the paper most):
1. **The finite-M conjecture has a known theory to lean on: the spiked-covariance (BBP) threshold.** With M history rows
   and N benchmarks, a factor whose signal-to-noise lambda^2/psi is below about sqrt(N/M) is not recoverable from
   the sample covariance at all, and above it the estimated loadings are shrunk. For the dense MTEB block (N~80,
   M~100, ratio ~0.8) that threshold is ~0.9, which would explain why held-out likelihood selects a small r and
   make "effective rank at given M" a prediction, not just a measurement. State the 3d conjecture as: the factors
   below threshold contribute their full variance to the floor, those above pay a shrinkage cost; then test by
   simulation. (Check the exact statement before citing: Baik-Ben Arous-Peche 2005 / Paul 2007 / Johnstone; I have
   not verified the references here.)
2. **Tighten 3e.** Das-Kempe's bound uses the *restricted* smallest eigenvalue over k-subsets, not the full
   matrix; the full-matrix minimum uniqueness (0.01-0.04) is the weakest version. Compute lambda_min of the
   k-subset correlation matrices on the fitted real models (cheap for k<=4, sampled for larger k); that gives a
   usable bound and may be the useful number to report. Also note: f(S) with W=Lambda_T'Lambda_T and T = complement of S is not a fixed
   set function (T moves with S); the guarantee holds for a fixed target set (group-transfer) or the all-benchmark weight
   Lambda'Lambda, and the text should say which.
3. **H1 and H5 can no longer fail as written.** "Fails if departing beyond what finite M explains" and "up to a quantified
   misspecification gap" absorb any outcome. Pre-declare a numeric tolerance (e.g. predicted vs measured RMSE at each k
   within the paired-bootstrap CI on synthetic data; on real data, relative gap <= X% over k in a set) and say what
   result would count as failing before the analysis role runs it. H1 and H5 largely overlap; merge or separate by
   synthetic (H5) vs real (H1).
4. The bound in 3c is attained only up to a factor 1.3-3.4 in the idea role's check; it ignores noise (infinite SNR).
   Say so, and present the water-filling/plug-in curve as the prediction and the bound as a sanity floor, not as the
   headline.
5. Conformal rule: leave-one-model-out residual quantile gives marginal coverage over exchangeable models; under
   temporal shift it cannot be expected to hold either, so H4's "conformal is more reliable" needs the test to be on
   coverage *and* on stopping-k error, and may fail; keep it as a hypothesis, not a premise.
6. Housekeeping: the Das-Kempe and Krause-Guestrin statements are cited from recollection; the report role must open
   them before use. Keep the 60-instance brute-force numbers out of the paper unless the analysis role reruns them.

Nothing else to add; no re-review is needed until the Brief or `idea/` changes again, or the analysis role's first
results come in (then I would review whether they carry the contribution, as asked by the standard for results).

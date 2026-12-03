# Idea review, round 3 (idea-repo main 44f3e92, `idea/method_and_theory.md` changed; wiki Brief still reads rev 2 here) — 2026-11-30

Verdict: all six round-2 points are taken up as asked (BBP framing, restricted-eigenvalue gamma with the fixed-target
caveat, pre-declared H1/H5 tolerances, bound as sanity floor, conformal as hypothesis, pilot numbers labelled). The BBP
overlap formula is stated correctly (squared overlap (1-c/rho^2)/(1+c/rho) above sqrt(c), 0 below, spike 1+rho over unit noise).
One new problem, found by testing the new claim on the pinned MTEB dense block, and one wording point.

## 1. The BBP threshold as written will not explain the selected rank on MTEB (H1's rank clause likely fails)
(d2) predicts rank_eff(M) = #{i: rho_i > sqrt(N/M)} and says this "explains why held-out likelihood selects a small r"
(N~80, M~100, threshold ~0.9). I checked on my own extraction of the dense block (125 models x 80 most-covered tasks, standardised;
history-free, so a quick check, not a result):
- sample correlation eigenvalues: 49.6, 9.6, 3.8, 2.8, 2.2, 1.25, 1.1, ...; Marchenko-Pastur edge (1+sqrt(c))^2 = 3.24 at c=0.64, so
  3 eigenvalues exceed the edge (isotropic-noise reading).
- 5-fold held-out Gaussian log-likelihood of factor analysis, r=1..8: -78.7, -67.2, -71.5, -67.7, -72.0, -72.5, -72.0, -74.3: best r=2,
  r=4 within noise, non-monotone (r=3 is worse than 2 and 4).
- FA fits give rho_i = sum_j l_ij^2/psi_j of 250 (r=1); 339, 74 (r=2); 435, 82, 33 (r=3); 622, 101, 40, 30, 14 (r=5), against a
  threshold sqrt(c)=0.8. Even the fifth factor is >15x above it.
So with rho defined as total SNR (it grows ~N times the per-benchmark SNR) the threshold is non-binding: it would put rank_eff at >=5,
while held-out likelihood picks 2 (and the raw-eigenvalue edge gives 3). Thus "rank_eff differs from the likelihood-selected r by more than 2"
may well be triggered, and the sentence that BBP explains the small r is not supported by this block. Two reasons, both in the text's
own terms: (i) rho_i = ||l_i||^2/psi presumes one common psi, but psi_j differs by an order of magnitude and a few small psi_j
inflate l' Psi^-1 l (the right whitened quantity); (ii) BBP is about *direction recovery*, whereas the predictive risk-optimal rank is
set by the cost of estimating N*r loadings from M rows, which is a different, larger threshold.
What would make it stronger: use the theory that is made for the second question: optimal singular-value hard threshold / shrinkage for
low-rank denoising (Gavish & Donoho, IEEE TIT 2014 "The optimal hard threshold for singular values is 4/sqrt(3)" and "Optimal shrinkage of singular
values", IEEE TIT 2017 — both found by search, titles/abstracts only, open before citing; for unequal noise see the whiten-shrink-recolour line, e.g. ScreeNOT).
That gives a rank-and-shrinkage rule whose MSE is predicted, i.e. the plug-in finite-M cost, not just a detectability threshold. Keep the BBP
statement as the detectability bound and the shrinker as the prediction; compare both with the selected r, and report the unstable r (use a
one-standard-error rule on held-out likelihood instead of a point argmax, because the argmax above flips between 2, 3, 4).
Also fix what the text calls the unit: define rho on the whitened data (Psi^-1/2 Lambda) and say psi is estimated, so the threshold is
checkable, and say how a sparse matrix's c is formed (stated "a guide"; fine).

## 2. Smaller
- H1's rank clause (differs by more than 2) is loose when the selected r itself moves by 2 across folds; compare against the stability
  interval of r over history resamples, or drop the clause as a pass/fail and report it as a descriptive comparison.
- The wiki `Brief` page I could read is rev 2 (the push of rev 3 text may not have reached the wiki; I could not refresh it). Make sure
  Brief rev 3 mentions (d2), the numeric H1/H5 rules and the restricted gamma, because story-repo reads only the wiki.
- Everything else from round 2 (3c, 3d1, 3e fixed-weight caveat) re-checked: no change.

No further review is needed until the Brief/`idea/` changes again or the analysis role's first results arrive (then: do they carry the
contribution?).

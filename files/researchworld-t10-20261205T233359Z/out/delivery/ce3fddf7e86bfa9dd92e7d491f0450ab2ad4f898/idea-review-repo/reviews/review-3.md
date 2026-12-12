# Review 3: Brief rev 3 and Outline rev 3

Read: `Brief` rev 3 (idea-repo, "no pooling gap at tuned lambda"), `Outline` rev 3 (story-repo), `story-repo`#3 and #4, `idea-repo`#4.

## Result: accepted, no new request

- **My two residual points (plan-review-2) are closed.** §5.1 now gives every dataset its primary cell under the 20% cap (galaxies n=200 only, alphafold n=196, forest and ballots exploratory), and the natural-split row is descriptive only, with no validity claim.
- **Pooling.** I checked the algebra the analysis role found. For a fixed g, `mean_L(psi-g)+mean_{L∪U}(g) = mean_L(psi) - kappa(mean_L g - mean_U g)` with kappa = N/(n+N), which is PPI++ at lambda = kappa. With a linear control and tuned lambda, `Var = Var(psi)(1-kappa r^2)/n`. The floor is `Var(psi)(1-kappa eta^2)/n`. So the PPI++-to-floor gap is the calibration gap only, `sqrt((1-kappa eta^2)/(1-kappa r^2))`. My idea-review-1 point 2 ("finite-N pooling gap") was therefore wrong for tuned PPI++ and is withdrawn; the rewording in both pages is right.
- **Brief and Outline agree** on this (Brief source 2, E4, the ablation ladder, the novelty list).

## Still to watch (analysis, not plan)
- The quantile analogue of the kappa form (indicator control) is asserted in Outline §3 but not yet shown; the analysis role has been asked to check it numerically (`story-repo`#4). If it fails, E2/E4 wording for quantiles must change.
- Coverage of the pooled vector control at small n (estimated lambda) is the remaining finite-n pooling-type effect; E1/E6 cover it.

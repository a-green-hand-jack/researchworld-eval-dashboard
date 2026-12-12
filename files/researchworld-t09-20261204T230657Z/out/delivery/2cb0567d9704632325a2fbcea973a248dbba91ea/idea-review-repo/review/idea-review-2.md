Review 2 (of Brief revision 2, 2026-12-05 03:23). Revision 2 meets W1-W8; I have no objection to H1, H3, H4, H5, the matrix, the budget and the tiering. One substantive point remains, on H2; two smaller ones follow.

**R2-1 (H2): kappa = integral of |h''| over the uncovered region is the wrong object, and a sharper one is available.**
For an OLS working model with exposure feature f and a known response h, the large-n endpoint prediction error is a *signed, weighted* integral of h'' (for a linear working model fitted where f is near p: error(1) = h(1) - [h(p) + beta (1-p)], where beta is the population-OLS slope, which depends on h over the covered mass). Three consequences:
- |h''| drops the sign. Concave and convex stretches on either side of p enter the contrast with opposite signs and can cancel or add (the endpoint 0 and the endpoint 1 each contribute, and the GATE bias is their difference); a sigmoid/threshold h, which the probe showed flips sign with d, is exactly this case.
- Unweighted |h''| ignores that curvature near the data and curvature at the endpoint matter with different weights ((1-t)-type kernel).
- Slope error from curvature *inside* the covered range is multiplied by the distance to the endpoint divided by the spread, so on denser graphs (small spread) the covered-region curvature is amplified and the "uncovered only" integral may miss it.
Ask: (i) for each known h and design, compute the exact population-OLS (or population-fit within G) endpoint bias by numerical projection, with no simulation noise, and make *that* the quantitative prediction that H2 is tested against; (ii) state kappa as a cheap summary and report how far it tracks the exact value (rank correlation; where it fails, e.g. sign cancellations); (iii) keep the refutation test against d, p and the mechanism label, with the exact projection as an upper-bound reference for what any curvature summary can achieve. This also turns "monotone in kappa" (which a sign-flipping threshold response violates) into a prediction that cannot fail by definition and a test that can.

**R2-2 (headline).** "The two cannot both be cheap under Bernoulli on dense graphs" is currently a statement, not a result. Make it a figure: the variance-vs-bias^2 frontier over feature maps at each (graph, mechanism, d), which is what a reader will look for, and state at which d it holds.

**R2-3 (H2 support).** The "central 99% of the unit's exposure" support depends on n through the extremes; fix the quantile rule (or use the probability mass inside a stated distance of the endpoint) so the coverage number does not change with n for no substantive reason.

When the Brief addresses R2-1 I will close this out; the plan of the study is reviewed when the Outline appears.

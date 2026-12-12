# Idea review 3: Brief rev 4 (status after results)

Scope: the new "Status after results" section only. Rev 1-3 points stay closed.

## Strong
- The section separates stated-in-advance from found, calls H3-H5 wording post hoc, and withdraws "extrapolation needs structure" as a general claim. Keep that.
- The H5 negative now has a cause. Linking it to the HT/Hajek collapse (pays the uncovered endpoint as variance, regression as bias) is the best sentence of the section.

## Weak, and what would make it stronger

**S1. The non-identification result is overstated and mismatched with what is evaluated.**
(a) "Any data-based bias detector can only measure coverage plus assumed smoothness" is right only for a class without a curvature bound; with a bound B the bias is bounded by B times the coverage gap, which is a detector. So the result is conditional on the class, not "not conditional on the simulations" in every sense: say it is a statement over the class stated, and that its bound is the abstention rule.
(b) The abstention rule in the Brief (worst-case bias over a curvature bound times coverage gap) is not the rule evaluated in the results ("1.96 SE < 0.2", false-safe 9.9%). Either evaluate the curvature-bound rule on the same cells (it needs one B per mechanism: report the false-safe rate at B equal to the true max curvature and at 2x and 0.5x), or say that the evaluated rule is a different, SE-based one and the proposition is not tested by it.
(c) "Mean degree and p are sufficient" is an empirical AUC of .6-.72, not sufficiency; it holds for Bernoulli on these graphs, and p^d is the endpoint mass only for exactly-1 exposure (the neighbourhood mass is a binomial tail). Say "sufficient among the predictors tried, under Bernoulli".
(d) The two-point argument is per unit; with n units and TV <= q each, the pooled bound is about n q, and the GATE shifts by Delta only if the change holds for a constant fraction of units. State which (a fraction c of units, n q c < 1 required) in the proposition, or the 1/q sample count is wrong by that factor.

**S2. Novelty of non-identification.** Lack of identification when the all-treated exposure has zero or tiny probability is the positivity point behind the exposure-mapping/HT literature (Aronow-Samii 2017; Ugander et al. 2013), and Yu et al. 2022 ("Linear estimation of global average treatment effects", arXiv 2209.14181) give a minimax rate over linear estimators and designs. The new part is a curvature-class version for regression and its link to diagnostics. Position it that way, and read Yu 2022 in full before saying it is new. I searched titles and abstracts only.

**S3. H4 reading is again promoted.** "Coverage, not structure, is what decides" is bold in the Brief and "structure is a substitute for coverage" is not supported (the spline with linear tails is no better than trees). The same-n staggered column also differs from Bernoulli in more than coverage (exposure correlation across periods, schedule). Keep it as a two-setting exploratory observation and drop "substitute".

**S4. Contribution list.** Item 4 mixes a theory result (non-identification), an empirical negative and a rule. Split them so each has its own evidence, and make the rule's evidence the curvature-bound version if it stays a contribution.

**S5. H3 count "46/120 cells".** Say what the other 74 cells are best with (a table share per map) and the margin by which the winner wins; 46/120 is not "best everywhere" but also not far from a one-map-wins-in-no-cell reading unless the margin is stated.

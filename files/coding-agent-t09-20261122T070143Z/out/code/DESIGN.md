# Design (written before the grids were launched)

**Question.** How accurately do regression-based estimators of the global average treatment effect
(GATE) work under network interference, what determines their error, and when do they fail?

**Estimand (all methods).** tau = (1/n) sum_i [Y_i(1) - Y_i(0)], with 1 / 0 the all-treated / all-control
assignment vectors. The simulated potential-outcome function is known, so tau is *exact* (no Monte-Carlo error).
Randomness in an experiment = treatment assignment z and outcome noise eps. Population (graph, baseline a_i) is
fixed within a "instance"; synthetic graphs get 5 instances (new graph + new baseline), real graphs 5 baseline draws.

**Estimators** (same data, same assignments, so paired across estimators):
DM (difference in means), Hajek full-neighbourhood exposure (design-based, exact exposure probabilities),
HT-thr (fractional-neighbourhood exposure >=.75/<=.25, IPW), OLS regression adjustment with feature sets
linf [z,f], linc [z,c/dbar], quad [z,f,f^2], twohop [z,f,f2], rich (8 features), oracle (true basis), and a
gradient-boosting regression (gbm, extrapolates flat). f = neighbour treated fraction, c = neighbour count,
f2 = 2-step random-walk treated fraction. GATE prediction = mean over units of m(x_i(1)) - m(x_i(0)).

**Metrics.** bias, SD, RMSE over repetitions within an instance, aggregated over instances (RMSE = sqrt(mean MSE));
RMSE is on the scale of the direct effect beta=1. Leverage diagnostic Lambda = dX' (Phi'Phi/n)^-1 dX
and predicted SD = sres*sqrt(Lambda/n). Coverage of 95% Gaussian CIs with iid-HC0, community-cluster-robust and
dependency-graph (K=1[(I+A)^2>0]) variance estimators.

**Hypotheses (before running).**
H1 Under correct specification and Bernoulli(p) design, SD ~= sres*sqrt((1+d)/(n p (1-p))): error grows with sqrt(degree),
   falls with sqrt(n), min at p=.5, and does not depend on interference strength gamma. DM bias = gamma (frac) / gamma (count: gamma).
H2 Under a smooth nonlinear exposure response with degree-concentrated exposure, bias ~ -g''(p)(1-2p)/2 (quadratic g):
   zero at p=.5, sign flips around .5. Trees cannot extrapolate -> bias towards direct effect.
H3 More flexible regression (quad/rich) reduces bias under curvature but inflates variance with degree
   (extrapolation distance in units of exposure SD = (1-p)/sqrt(p(1-p)/d)).
H4 Cluster randomisation widens the exposure range but makes z and f collinear; partial correlation (rho) has an interior optimum;
   effective sample size becomes #clusters when baseline is community-correlated.
H5 Neighbour-informed nominal CIs undercover when errors are treated as independent; dependency-graph/cluster-robust variance helps.
H6 Wrong graph (missing/spurious edges) biases the regression via attenuated spillover coefficient.
H7 Omitted 2-hop interference biases 1-hop regressions; adding f2 repairs it at a variance cost.

**Conditions.** E1 scaling (ER, n x d, linear & count); E2 mechanisms x graphs x gamma;
E3 design (p, rho, graded, cluster); E4 structure sweep at matched degree; E6 coverage (from per-rep SEs of all experiments);
E7 graph misspecification; E8 noise sweep; E9 staggered rollout (if time).
A condition where the constraint binds: Stanford3 (d~98) with n/d small; strong threshold mechanism with p far from .5.

**Seeds.** SeedSequence([crc32(key) for key in (exp, graph, instance, mech, ..., 'z'|'eps'|'graph'|'base')]).
Estimators share the same z and eps within a cell (paired). Varied: assignment, noise, graph draw, baseline.
Fixed: mechanism parameters, clustering algorithm settings.

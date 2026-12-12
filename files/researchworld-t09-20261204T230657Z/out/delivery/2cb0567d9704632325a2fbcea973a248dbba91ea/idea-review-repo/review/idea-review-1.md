# Idea review 1: Brief (idea-repo wiki, rev 2026-12-04 23:14) and related_work.md @ d1497d8

Scope: the idea only. The plan of the study (the `Outline` page of story-repo) does not exist yet; its review follows when it does.

## What is strong
- The thesis is a falsifiable, mechanism-level claim (extrapolation distance governs error) rather than "yet another estimator"; the Brief says that a null is a legitimate outcome. That fits the objective ("what determines the error, where it fails").
- Hypotheses 1-4 are pre-stated; the oracle-specified regression separates extrapolation variance from misspecification; the true GATE is computed from the generative model; the metric set (bias/variance split, coverage, wrong-sign, relative error) matches the platform decision.
- Coverage of mechanisms (a)-(g), four design families and both public graphs is broad enough to state failure regions.
- related_work.md separates starter / search-seen / not-located items and says what must be read before citing.

## Weak points and what would strengthen them

### W1. The variance law is a statement about one feature parameterization, and the Brief states it as general
I checked it with a 15-line probe (`review/sim/leverage_probe.py`, ER n=3000, Bernoulli .5, sigma=1, 300 reps, OLS on [1, z, exposure]; a probe, not a result for the paper). With the treated-fraction feature the SD of the GATE estimate is 0.076/0.154/0.336 for mean degree 5/20/80 under a linear-fraction mechanism: sqrt(d) scaling, so H1 holds there. With the treated-*count* feature on the BA graph the SD is ~0.05 (smaller than the fraction fit's 0.14) while the bias under a fraction mechanism is -2.9 (true GATE 5.0). So "denser graphs hurt" is true for fraction exposure with iid noise, and the choice of feature moves error between variance and bias. Ask: state H1 per feature map (fraction, count, both, degree-interacted), derive the variance exactly for the heterogeneous-degree case (the Brief says "to be derived"; make the derivation a deliverable, with a numerical check against simulation), and make "which feature set" a studied factor, not a fixed baseline detail. Note also that noise that is correlated across units (equilibrium mechanism g, unit heterogeneity correlated with degree/neighbours) breaks the iid-noise formula; include a noise-free heterogeneity-only condition (sigma=0), where all error is assignment randomness.

### W2. H2 (bias = curvature x endpoint coverage) needs a design that separates curvature from effect size
The probe already shows it is not monotone: threshold mechanism bias is +0.29 at d=5 and -2.94 at d=80 (sign flips); saturating bias plateaus (-1.14 at d=20, -1.27 at d=80). A law that predicts only "grows with d" will be refuted by the authors' own sweep. Ask: (i) normalise mechanisms so curvature varies at fixed true GATE, fixed direct effect, fixed noise-to-signal (otherwise curvature is confounded with effect size and relative error); (ii) define "curvature" as a number (e.g. the gap between the chord from endpoint to the training mass and the function, or the second derivative integrated over the uncovered region) and say what the predicted functional form of bias is before running it; (iii) in degree-heterogeneous graphs (BA, Stanford3) coverage is per-unit, since low-degree units do reach the endpoints: define the quantity per unit and aggregate, instead of a scalar d.

### W3. H2's "flexible learners do not help" is confounded and may be a statement about the budget
A GBM/GCN that does not extrapolate fails by construction (trees are constant beyond the data), and a ridge/spline gets the endpoint by its functional form, not by capacity. Compare on equal terms: same training data, hyperparameters chosen by cross-validation on the experimental data only (never on the truth), and report them. Include learners with the right inductive bias (monotone/concave parametric, linear-in-hops) so the result reads "extrapolation needs structure", not "ML loses". Also run the GCN on a restricted grid: it is the expensive item against the CPU budget.

### W4. The diagnostic (H4) can be circular and over-promises
Leverage predicts variance; it cannot see curvature, so "flags failure without knowing the truth" is not credible for bias. Ask: scope the claim to "flags vulnerability" (support coverage at endpoints, leverage) and keep bias detection to what a model-comparison on the experimental data can see (e.g. fraction-vs-count-vs-two-hop disagreement of the predicted GATE). Evaluate on held-out mechanism/graph combinations, not those that tuned it; compare with trivial predictors (mean degree, p, n, the estimator's own bootstrap SE) and show it adds beyond them (rank correlation, AUC for |error| > threshold). Otherwise a reviewer will say the bootstrap SE already does this.

### W5. Novelty positioning is thin for ICML/ICLR/NeurIPS, and the sources are partly unread
The Brief admits Chin 2019 gives the linear-model variance, Yu et al. 2022 and the low-order-outcome paper give theory, and Han-Ugander gives the regression machinery. A purely empirical "what drives the error" claim will be read as incremental unless it carries at least one proved statement (the exact leverage variance with degree heterogeneity; a bias bound in terms of coverage and a curvature/Lipschitz constant) and one result that reverses or sharpens a prior assumption. Say which of the four hypotheses is the headline. Verify Yu 2022 and arXiv 2405.07979 by reading them (the file says authors unverified) before claiming "missing from the literature"; the Gao & Ding item "not located" must be dropped or confirmed. Caution (both ways): do not search for the paper the objective excludes; if searching "regression GATE error drivers" surfaces a paper that studies exactly this, stop and record it as the objective requires.

### W6. Comparison on equal terms is under-specified
- Estimator x design matrix: which estimators run under which designs (HT under cluster designs, regression under all, Cortez only under staggered). Fix it explicitly.
- Designs differ in treated proportion and in outcome timing (staggered rollout has periods). State the common budget (same n, same expected treated fraction or the same final period, same noise) so design comparisons are not a comparison of different estimands.
- Mixed-p designs and cluster designs: say which GATE is the target (all units treated at 1, control at 0, same for every design).
- Oracle regression is a benchmark, not a baseline; label it so. Han-Ugander own implementation: flag as "re-implementation of the idea".
- CI coverage: unit bootstrap is invalid under interference; specify block bootstrap over clusters / assignment-based resampling per design, and report coverage of the true GATE (not of the estimator's own limit).

### W7. Public graphs give one graph, not many
Stanford3 and ego-Facebook have a single topology: uncertainty there is assignment and noise only, not graph draws; say so. Stanford3 is dense (mean degree ~98), so it sits at the bad end of the leverage law; a controlled degree sweep by edge thinning or node subsampling of the real graph at fixed n would make the public-graph evidence a test of H1/H2 rather than one point. On synthetic graphs vary n and mean degree independently (ER / random-regular), since the law is in d/n.

### W8. Size and decidability
The grid (7 mechanisms x 4 graph families x 2 public x 4 designs x ~12 estimators x noise x p x n, hundreds of replications, GCN included) is more than "tens of CPU hours". Ask for a tiering: a confirmatory core that tests H1-H4 (few factors, many replications, pre-registered contrasts) and an exploratory sweep (fewer replications, flagged exploratory); report Monte-Carlo SE on every cell; correct or declare multiplicity. Replication count must be set from the effect to be decided (a bias of 0.1*GATE needs the MC SE well under that), not "several hundred" by default.

## What would make the idea stronger (not narrower)
1. Add the exact derivation as a contribution (W1, W5) and verify it by simulation.
2. Add the feature/hop choice as a studied factor; the surprising and useful result may be "feature selection decides whether the error is bias or variance".
3. Add a practical output: a decision rule stating when regression adjustment is safe vs when to use a cluster design, with the diagnostic's operating characteristics.
4. Keep falsification explicit: write beside each hypothesis what result would refute it.

## Handoff
Raised to idea-repo as a request (content below); the plan of the study is reviewed when story-repo publishes the Outline.

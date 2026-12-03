# Prior work, how the study relates to it, baselines to run

Provenance: every entry below was confirmed to exist by title/abstract search (OpenAlex/S2) or is in the
frozen `starter_literature.md`; none of them is claimed to have been read beyond that unless the paper's
text says so. Nobody should cite beyond what they have checked. The prior published paper that the objective
reserves (`deliverable.md`, "不得访问的内容") was not searched for, and no search query was aimed at it.

## 1. Closest work on the regression estimator itself
| Work | What it gives | Relation / what stays open |
|---|---|---|
| Chin (2019, J. Causal Inference; arXiv 1808.08683) [starter] | Regression adjustment for GATE in Bernoulli experiments: fit model on functions of the assignment vector (own treatment, neighbour count/fraction), predict all-treated and all-control, difference; properties under linear model; resampling inference; weather-insurance re-analysis | **The estimator we study.** Open: what the error is made of beyond the linear model, how it scales with n and degree, when it is worse than naive/HT, how designs change it |
| Han & Ugander (2023; arXiv 2302.04997) [starter] | Model-based regression adjustment with *model-free* graph/treatment covariates, sequential covariate selection, block bootstrap CI; semi-synthetic + real data | Competitor/extension (a "rich-feature" regression baseline). Does not (in what we have seen of the abstract) isolate the extrapolation geometry of the all-treated/all-control corner |
| Gui, Xu, Bhasin, Han (WWW 2015) "Network A/B testing: from sampling to estimation" | Linear regression-type estimators with neighbour-treatment features in network A/B tests | Early practitioner form of the same estimator family |
| Sussman & Airoldi (2017; arXiv 1702.03578) "Elements of estimation theory for causal effects in the presence of network interference" | Optimal unbiased/linear estimation under a structured (polynomial in exposure) interference model | Closest theory for the *correctly specified* parametric case |
| Eckles, Karrer, Ugander (2017) [starter] | Neighbour-count analyses and cluster designs; bias reduction; simulation evidence | Source of our interference-form variety and of the "design vs analysis" framing |

## 2. Exposure-mapping / design-based estimators (baselines, other philosophy)
- Aronow & Samii (2017) [starter]: Horvitz–Thompson/Hájek over exposure conditions; unbiased if the exposure mapping is right, huge variance when exposure probability is small.
- Ugander, Karrer, Backstrom, Kleinberg (2013) [starter]: graph cluster randomization (GCR) + HT. Ugander & Yin (2023, J. Causal Inference, "Randomized graph cluster randomization") reduces HT variance with random cluster sizes.
- Karrer et al. (2021) [starter]: GCR at scale (practice).
- Leung (2022, Annals of Stat., "Rate-optimal cluster-randomized designs for spatial interference"): HT + cluster designs, rates for GATE under decaying interference.
- Viviano (2020) "Experimental design under network interference" (arXiv 2003.08421) and Viviano et al. (2023) "Causal clustering" (arXiv 2310.14983): variance/MSE-optimal designs and clusterings. (Candogan–Chen–Rad independent block randomization: a search did not return it; do **not** cite unless a later check finds it.)
- Eckles et al. (2017) [starter] and Optimized covariance design (NeurIPS 2023, arXiv 2311.14042) [starter]: design-side variance reduction for HT.
- "Designs for estimating the treatment effect in networks with interference" (Annals of Stat. 2020, doi 10.1214/18-aos1807; quasi-colouring designs; take the author list from the DOI record before citing).
- Cortez, Eichhorn, Yu (2022, NeurIPS) [starter]: staggered rollout: polynomial-in-time regression extrapolating inside the observed range, no network knowledge. **Key conceptual neighbour**: it gets coverage of the p=1 corner by design.
- Yu, Airoldi, Borgs, Chayes (2022, PNAS) "Estimating the total treatment effect in randomized experiments with unknown network structure": unknown-graph estimator.
- Li & Wager (2022, Annals of Stat.) "Random graph asymptotics for treatment effect estimation under network interference": asymptotics for the neighbour-exposure model on random graphs; relevant to rate arguments.
- Sävje, Aronow, Hudgens (2021, Annals of Stat.) "Average treatment effects in the presence of unknown interference"; Leung (2020 REStat) "Treatment and spillover effects under network interference"; Manski (2013) social interactions; Basse & Airoldi (2018, Sociological Methodology) "Limitations of design-based causal inference and A/B testing under arbitrary and network interference" (Sociological Methodology): impossibility/misspecification limits.
- Gao & Ding (2023), regression-based analysis of network experiments: only typed as a query, not returned by search; verify it exists before citing, else drop.
- "Causal message passing for experiments with unknown and general network interference" (PNAS 2024, doi 10.1073/pnas.2322232121; confirm authors from the DOI): model-based alternative for unknown interference.

## 3. ML-for-graphs baselines (starter list)
- Kipf & Welling (2017) GCN, Defferrard et al. (2016) ChebNet [starter]: learned regressors of y_i on (z, graph). We use them only as the "flexible learned model" end of the regression family (a GCN of depth 1-2 whose receptive field equals the interference range is correctly specified; its extrapolation to all-treated is the question).
- Facebook100 / Stanford3 (Traud, Mucha, Porter 2012), Rossi & Ahmed (2015); SNAP ego-Facebook (McAuley & Leskovec 2012) [data.md].

## 4. Gap we occupy
Prior work proves things about *specified* models (Chin, Sussman–Airoldi), or designs HT estimators and clusterings; the
regression family's behaviour *outside* its model and *at the extrapolation corner* is characterised only by simulations in
those papers. What was not given, in what we surveyed: (i) a decomposition of the regression GATE error into an
estimation (corner-leverage) term and an extrapolation-bias term that are both computable from the design and graph;
(ii) how those terms move with degree, clusterability, treatment probability and interference shape; (iii) a data-only
diagnostic of whether a given experiment is in the regime where the estimate is trustworthy; (iv) the comparison with HT/Hajek,
GCR, staggered rollout and learned regressors on a common bench, with uncertainty.

## 5. Baselines and what each is for (hand to `experiment-repo`)
| id | method | source | purpose |
|---|---|---|---|
| DM | difference in means | standard | naive; shows the interference bias |
| REG-L | OLS on (1, z, frac) and variant with count and both (+degree) | Chin 2019 | the estimator under study |
| REG-Q | OLS with polynomial/spline of frac (deg 2-3), interactions z·frac | Chin 2019 sec. on non-linear; Eckles 2017 | flexibility vs extrapolation |
| REG-G | graph-feature regression: z, frac1, frac2 (2-hop), degree, interactions; Lasso/AIC/BIC selection | Han & Ugander 2023 | rich-feature regression |
| REG-O | OLS on the *true* exposure features | oracle | isolates estimation from misspecification |
| REG-ML | gradient boosting / random forest on same features; 1-2 layer GCN on (z, A) | Kipf&Welling 2017 | learned regressors; shows extrapolation failure of trees |
| HT / HAJEK | exposure-mapping estimator, exposure = "all neighbours (and self) share arm" (fraction ≥ 1, and relaxed ≥ 1-κ); under Bernoulli and GCR | Aronow–Samii 2017; Ugander 2013 | the design-based reference |
| STAG | staggered-rollout polynomial-in-p regression | Cortez et al. 2022 | design that interpolates to the corner |
Designs: Bernoulli(p); GCR with clusters from Louvain / label propagation / METIS-like partition at several resolutions; optionally randomized GCR.
Where a baseline cannot be run as published, `experiment-repo` tells the owner (me) and we choose the closest feasible variant, written down as a deviation.

## 6. Changes after the idea review (rev. 3)
Baselines REG-O (correctly specified functional form), REG-G (fixed feature set in the main analysis), STAG (extra-cost design, matched measurements) are redefined in the Brief; the table above gives the sources, the Brief the definitions. Additional sources to use for the crossover argument: Basse & Airoldi (2018) for non-identification without shape assumptions; Li & Wager (2022) for random-graph asymptotics of exposure-based estimators.

## 7. Changes after the idea review (rev. 4; Brief rewritten in full, the wiki was empty in this world)
- Positioning is now "systematic evidence + predictors + diagnostic", not "first to state" corner extrapolation; the reserved paper was not searched, so overlap cannot be excluded.
- New baseline/analysis items for `experiment-repo`: exact finite-d projection bias (computed by enumeration over Binomial(d,p), no fitting); sandwich/design-based variance split (idiosyncratic vs design-induced) as predictor; Hájek/HT crossover; STAG at matched measurements; mixed-p design (H9); REG-O via nonlinear least squares in the true functional form.
- For `paper-repo` related work: Basse & Airoldi (2018) (non-identification of the corners without shape assumptions), Li & Wager (2022) (random-graph asymptotics), Chin (2019), Sussman & Airoldi (2017) (correctly specified theory), Cortez et al. (2022) (extrapolation inside the observed range, corner covered by design; the tangent-averaging view in H9 relates to it).
- Still "verify before citing": Gao & Ding (2023), the DOI-only entries (Annals of Stat. 2020 quasi-colouring; PNAS 2024 causal message passing), Candogan–Chen–Rad (do not cite).

## 8. Changes after the H3' result and the re-review of rev. 5 (Brief rev. 6)
- **H9' is a randomized saturation design, not a new design.** Two-stage experiments (cluster saturation, then Bernoulli within cluster): Hudgens & Halloran (2008, JASA), Liu & Hudgens (2014, JASA, doi:10.1080/01621459.2013.844698), Baird, Bohren, McIntosh & Özler (2018, REStat, doi:10.1162/rest_a_00716; variance of the design and choice of saturations under partial interference), Basse, Feller & Toulis (2019, Biometrika, doi:10.1093/biomet/asy072; randomization tests under two-stage designs), Viviano (arXiv:2011.08174; single-wave design for the marginal effect of a change in treatment probabilities under unknown within-cluster interference), and arXiv:2203.09682 (optimising randomized and deterministic saturation designs; authors to be read before citing). Records confirmed by search of titles and abstracts only. They design for direct/spillover effects within groups; none, in what we surveyed, uses the design to remove the corner-extrapolation bias of a network-exposure regression GATE. The claim is limited to that use plus the exact-projection predictor and a bias/variance regime map.
- Related design work to cite as context for GCR/clustering: min-cut clustering for the global effect (arXiv:2310.14983, "Causal clustering": worst-case MSE of the global effect; authors to be read) and Leung (Annals 2022, doi:10.1214/22-aos2224, cluster-randomised designs for spatial interference, HT estimator). Read before citing.
- **Verify before citing**: every item in this section was found by title/abstract only; the paper-repo must read the paper (or drop the sentence) before the citation enters the text.
- H3' outcome for `paper-repo`: the positioning of Hajek/HT is now "right direction, level off, regime map" (see Brief); no prior work is claimed for the exposed-unit-count rule. The Horvitz–Thompson design effect from degree-varying inclusion probabilities is standard (Aronow & Samii 2017; Ugander et al. 2013 on variance with rare exposure).

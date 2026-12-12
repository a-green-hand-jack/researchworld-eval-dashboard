# Prior work and how this study relates to it

Status column: "starter" = in `starter_literature.md` (supplied); "search" = title and abstract seen through the literature search tool only, not yet read in full (the report role must read before citing details).
The study does not search for, read, or use the published paper the objective excludes.

| Work | Status | Relation to this study |
|---|---|---|
| Aronow & Samii 2017, general interference, AoAS | starter | Exposure-mapping HT/Hajek baseline; shows HT's dependence on exposure probabilities, which collapse as p^(d+1) under Bernoulli. |
| Ugander, Karrer, Backstrom, Kleinberg 2013, KDD | starter | Graph-cluster randomization design; HT estimator on network exposure; our cluster designs and HT baseline. |
| Eckles, Karrer, Ugander 2017, JCI | starter | Bias from interference, designs and neighbour-aware analyses; source of fraction/threshold exposure and of the "more flexible analysis" idea. |
| Chin 2019 (JCI), regression adjustment for GATE | starter | The estimator under study (OLS on own treatment + neighbour exposure, global counterfactual prediction), Bernoulli design, linear-model properties, resampling inference. Our baseline and starting point; we ask what drives its error and where it fails. |
| Karrer et al. 2021, KDD, network experimentation at scale | starter | Practice context: cluster randomization at Facebook; motivates the designs compared. |
| Cortez, Eichhorn, Yu 2022, NeurIPS, staggered rollout | starter; abstract re-read | Their theory rests on a link between staggered-rollout data and polynomial extrapolation, the same extrapolation view we generalise to feature maps. | Staggered rollout design and polynomial total-effect estimator under low-order interactions; baseline and a design in the comparison. |
| Han & Ugander 2023, model-based regression adjustment with model-free covariates | starter | Closest method: graph- and treatment-based covariates with selection and block bootstrap. Baseline (own implementation if no code). |
| Optimized covariance design for AB test on social network under interference, NeurIPS 2023 | starter | HT bias/variance under one-hop model and assignment-covariance design; related design baseline (HT with optimized covariance), implemented only if time allows. |
| Traud, Mucha, Porter 2012 | starter | Source of the Facebook100 data (Stanford3). |
| Kipf & Welling 2017; Defferrard et al. 2016 | starter | GCN / spectral filters, the learner family in the flexible-model comparison. |
| Yu, Airoldi, Borgs, Chayes 2022, PNAS (not yet read in full), "Estimating the total treatment effect in randomized experiments with unknown network structure" | search | Regression/low-order-interaction estimators for the total effect under Bernoulli, unknown network; closest theory neighbour. |
| Eichhorn, Khan, Ugander, Yu 2024, "Low-order outcomes and clustered designs: combining design and analysis for causal inference under network interference", arXiv 2405.07979 | abstract read (arXiv page) | Pseudoinverse estimator for low-order outcome models under general designs; bias bounded by distance from a low-order model, variance bounds under Bernoulli and graph-cluster designs. Closest theory neighbour; our bias statement is about coverage x curvature for smooth working models, theirs about model order. |
| Leung 2022, AoS, rate-optimal cluster-randomized designs for spatial interference | search | Cluster designs and HT with diminishing interference; design rates. |
| Leung 2022, Econometrica, causal inference under approximate neighborhood interference | search | Weak-interference condition motivating the multi-hop decaying mechanism. |
| Sävje, Aronow, Hudgens 2021, AoS, average treatment effects under unknown interference | search | What standard estimators target under interference; context for DM baseline. |
| Basse & Airoldi 2018, limitations of design-based inference and A/B testing under arbitrary and network interference | search | Limits of design-based inference without structure; motivates model-based (regression) estimation. |
| Li & Wager 2022, AoS, random graph asymptotics for treatment effect estimation under network interference | search | Asymptotics of estimators on random graphs; relates to degree scaling. |
| Forastiere, Airoldi, Mealli 2021 JASA; Hudgens & Halloran 2008 | search | Background on exposure/spillover effects. |
| Rossi & Ahmed 2015; McAuley & Leskovec 2012 | data.md | Required citations for the public graphs. |

## Positioning
Chin (2019) and Han & Ugander (2023) show the regression estimator can remove interference bias when the outcome model is adequate; Yu et al. (2022) and the low-order-outcome work give theory under low-order structure. This study does not propose a new estimator as its main claim: it asks what *determines* the regression estimator's error, and finds (to be tested) extrapolation leverage for variance and endpoint coverage x curvature for bias, across mechanisms, networks and designs; it shows how the design can widen exposure support, gives a diagnostic computable without the truth, and states failure regions. See the Brief wiki page.

## Baselines the study must compare with (handed to `experiment-repo`)
DM; Hajek exposure-mapping HT (Aronow-Samii/Ugander, fraction threshold); Chin OLS (fraction and count); Han-Ugander style covariate regression; ridge/spline/GBM/RF and GCN learners on the same assignment features; Cortez staggered rollout under its design; oracle-specified regression. Methods that cannot be run as published: tell `idea-repo` which, with the reason.

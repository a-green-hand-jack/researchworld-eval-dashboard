# What the study takes from prior work (experiment-repo)

Reading level is stated per source: **full text** = read in the sections relevant here; **abstract** = title/abstract/metadata
only (via OpenAlex / arXiv). Nothing below was copied from sources not consulted; claims about a paper not read in full
are limited to what its abstract says. The task's reserved paper (see `deliverable.md`) was neither searched for nor read.

| Source | Level | What we take / how we relate |
|---|---|---|
| Chin (2019), *Regression adjustments for estimating the global treatment effect in experiments with interference*, J. Causal Inference | full text (intro, estimator, Thm 1-2, simulation 5.2-5.3) | The estimator class under study: fit outcome on features built from (z, graph), predict at all-treated / all-control, average the difference; two-arm OLS formulation (`reg_int` is the equivalent single-regression, fully interacted version); linear-in-means dynamic simulation (our `dyn`, Eckles-style) and WS graph; Monte-Carlo variance estimator (our `reg_int_chin` SE). He gives unbiasedness in the linear model and a variance formula; we study the *size and drivers of error* across mechanisms, degree, n, designs, and misspecification. |
| Han & Ugander (2023), *Model-based regression adjustment with model-free covariates for network interference* | full text (abstract, method, selection) | ReFeX-LASSO feature generation and selection; our `refex` is a lite re-implementation (2 aggregation rounds over {z, log degree}, correlation pruning, LASSO with unpenalised treatment, OLS refit), not their code. |
| Aronow & Samii (2017), Annals of Applied Statistics | abstract (starter list) | Exposure mappings, HT / Hajek estimators: our `ht1.0` / `ht0.75` baselines (Hajek form, Monte-Carlo exposure probabilities). |
| Ugander, Karrer, Backstrom, Kleinberg (2013), KDD | abstract (starter list) | Graph-cluster randomisation and full-neighbourhood exposure; our cluster designs (Louvain clusters) and `ht1.0`. |
| Eckles, Karrer, Ugander (2017), J. Causal Inference | abstract (starter list) + as described in Chin (2019) | Dynamic linear-in-means outcome used for simulations. |
| Karrer et al. (2021), KDD; Cortez, Eichhorn, Yu (2022), NeurIPS; optimised covariance design (2023) | abstract (starter list) | Context only. Staggered-rollout (Cortez et al.) needs a temporal rollout design and is **not** run here (stated as a limitation). |
| Leung (2022), Econometrica, *Causal inference under approximate neighborhood interference* | abstract (OpenAlex) | Motivates multi-hop decaying interference (our `twohop`, `dyn`). |
| Li & Wager (2022), Annals of Statistics, *Random graph asymptotics for treatment effect estimation under network interference* | abstract (OpenAlex) | Context for random-graph asymptotics; we are simulation-based. |
| Sävje, Aronow, Hudgens (2021), Annals of Statistics | abstract (OpenAlex) | Estimands under unknown interference; context. |
| Yu, Airoldi, Borgs, Chayes (2022), PNAS | abstract (OpenAlex) | Estimating total treatment effects with unknown network (relevant to our graph-misspecification experiment E6). |
| Basse & Airoldi (2018), Sociological Methodology | abstract (OpenAlex) | Limits of design-based inference under arbitrary interference; context. |
| Gui et al. (2015), WWW, *Network A/B testing* | abstract (OpenAlex) | Motivation. |
| Lin (2013), AoAS, *Agnostic notes on regression adjustments* | abstract (OpenAlex) | Regression adjustment under SUTVA; our estimators are its interference analogue. |
| Traud, Mucha, Porter (2012); Rossi & Ahmed (2015); McAuley & Leskovec (2012) | data pages (task data.md) | Stanford3 and ego-Facebook graphs: see `REPRODUCE.md` for hashes. |
| Kipf & Welling (2017); Defferrard et al. (2016) | not used | GNN estimators were considered and not run. |

Positioning (what is new here, to be checked against the final results by `paper-repo`): a systematic, factor-by-factor
simulation of the *error* of the regression-GATE family — variance scaling in n and degree, extrapolation bias,
dependence on design and network structure, graph misspecification, and what cross-validation can/cannot reveal.

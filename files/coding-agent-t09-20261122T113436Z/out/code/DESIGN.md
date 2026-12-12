# Design (written before any grid run)

## Question
How accurate is a regression-based estimator of the global average treatment effect (GATE) under network
interference, what determines its error, and when does it fail?

## Estimand
Units i=1..n on graph G*. Mean outcome mu_i(z), z in {0,1}^n. GATE tau = mean_i [mu_i(1) - mu_i(0)]
(finite population; computed exactly from the DGP). Observed Y_i = mu_i(z) + eps_i, eps_i ~ N(0, sigma^2),
redrawn each replication (noise cancels in tau). Randomness over replications: treatment draw + eps.
Each (world, replication) uses seeds derived from (cell id, rep).

## Estimators (all estimate tau; regressors use the OBSERVED graph G_obs)
- dm: difference in means (= OLS on [1,z]). Targets the direct effect only under no interference.
- frac: OLS [1,z,g], g = neighbour treated fraction (Chin 2019 style); prediction at all-1 / all-0.
- count: OLS [1,z,c], c = neighbour treated count.
- fracdeg: [1,z,g,ld,z*ld,g*ld], ld = standardised log degree.
- hop2: [1,z,g,g2], g2 = 2-step random-walk treated fraction.
- poly3: [1,z,g,g^2,g^3] (flexible in exposure, extrapolates polynomially).
- gbm: HistGradientBoosting on (z,g,g2,ld) (flexible, no extrapolation by construction).
- ridge: ridge (CV) on a dictionary (z,g,c/dbar,g2,ld, squares, interactions) - Han&Ugander-flavoured.
- hajek_cluster: Hajek estimator with full-neighbourhood exposure (Ugander et al. 2013) - design-based baseline.
All share the same data and the same replication (paired).

## Metrics
bias, RMSE (absolute, and relative to |tau|), over R replications; MC s.e. reported. 95% CI coverage
for OLS estimators (HC sandwich delta method, and cluster-robust variant). Predicted-SE diagnostic:
sigma*sqrt(c'(X'X)^{-1}c) ("extrapolation leverage"), compared with empirical SD.
Rationale: RMSE = sqrt(bias^2 + var) separates misspecification from variance; relative error is what matters
to a decision maker and is comparable across DGPs; coverage tests inference claims.

## Hypotheses (stated before looking at results)
H1 (variance, correct specification): for frac under Bernoulli(p), Var(tau_hat) ~ sigma^2 (1 + d_H)/(n p q),
    d_H = harmonic mean degree: error grows with sqrt(degree), shrinks as n^{-1/2}.
H2 (design): cluster randomization with good clusters reduces both the extrapolation variance and
    the misspecification bias of regression; the gain falls with cluster quality (fraction of edges cut).
H3 (misspecification): under nonlinear exposure-response (saturating, threshold), regression bias does not
    vanish with n; relative bias grows with extrapolation distance (1 - mean g observed) under Bernoulli.
H4 (flexible learners): gbm cannot extrapolate beyond observed exposures under Bernoulli on dense graphs.
H5 (graph error / longer range): bias grows with the share of interference not carried by the observed one-hop
    graph (edge noise, 2-hop, equilibrium spillovers).
H6 (vs DM): regression beats DM when interference ratio r is large; DM wins (lower RMSE) when r small, n small, or graph dense.
H7 (inference): HC-sandwich CI undercovers under misspecification and under dependence through clusters.

## Factors and levels (core grid; see run configs)
graph in {SBM, BA, WS, Stanford3, ego-Facebook (LCC)}; n; design in {bernoulli p=0.5, cluster (Louvain), bernoulli p in {.1,.25}};
DGP form in {lin_frac, lin_count, concave, threshold, twohop, equilibrium}; spillover ratio r in {0, 0.5, 1, 2};
noise sigma; community baseline ICC; direct-effect heterogeneity; edge noise q in {0,.1,.3,.5}.
Wide range chosen so the proposed regression breaks at one end (dense graph + Bernoulli + threshold response; q=0.5).

## Analysis -> grid property
| analysis | needs | grid has |
| scaling in n (H1) | same graph family at several n, correct-spec DGP | SBM/BA/WS n in {1k,2k,4k,8k,16k} |
| degree (H1,H2) | mean degree sweep at fixed n | SBM/ER degree sweep |
| design (H2) | same world, both designs | paired seeds across methods and outcome models within a replication (the treatment and noise draws of different designs are independent) |
| methods compare | all estimators on same draws | yes, one draw -> all estimators |
| coverage (H7) | CI per OLS estimator per rep | saved per rep |
| bias vs n (H3) | nonlinear DGPs at several n | yes |
| extrapolation distance | per-rep exposure mean | saved |
Seeds: SeedSequence([cell_hash, rep]); graph worlds drawn once per cell (world_seed) and fixed across reps,
so reported uncertainty is conditional on the world (graph, baselines) -- additional worlds (3 graph draws) for synthetic graphs.
Variance sources: treatment draw, noise: varied. Graph draw: 3 worlds per synthetic cell. Louvain clusters: fixed per graph.

## Addendum (written after the runs): deviations from the design above and additions
- Default cluster design: Louvain clusters with communities larger than n/40 recursively split (>= 40 clusters); an uncapped Louvain partition gave only 10-16 clusters on the real graphs in the pilot (cluster randomisation of 10 units is not a sensible design). Cluster size is varied in block E7.
- Hypothesis labels H1-H7 above were not shown in the paper; the paper reports which expectations held (Discussion).
- gbm was restricted to the linear and threshold outcome models at r = 1 (cost); the first launch (38 processes on a 4-core quota) was aborted after 12 min and nothing from it is used; the grid was then relaunched with 4 processes (R = 300 instead of 200).
- Grid sizes: scale 20 worlds, degree 36, family 24, nuisance 20, edge noise 16, cluster size 9, real 6 = 131 worlds. Block E8 (oracle-form regression, dose design, p = 0.75/0.9) and the q_e = 0 worlds for E6 were added after the main grid, in a separate output directory (raw_extra) and are labelled as such in the paper.
- Added after the main grid: closed-form checks (theory_check.py), noise-free projection biases (proj_bias.py, het_mechanism.py), the power-law fit of the error in n and d_H (analysis.py).
- Not done: block-bootstrap intervals, the full Han-Ugander selection procedure, staggered roll-outs.
- E9 (baseline alignment: community effect of the baseline defined on coarse Louvain communities or random groups instead of the design clusters) was added after seeing that the Stanford3 cluster penalty could not be explained by the aligned community baseline alone; output in `results/raw_align`.

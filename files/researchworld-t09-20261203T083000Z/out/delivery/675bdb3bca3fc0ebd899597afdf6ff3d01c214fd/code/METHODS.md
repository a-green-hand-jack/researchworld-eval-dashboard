# What the code computes (definitions as implemented)

All statements below are read off the functions named in brackets. `W = D^-1 A` is the row-normalised adjacency
(true graph `g`, or the analyst's graph `gh` for the estimators), `z` the 0/1 assignment, `deg` the degree.
Every graph is the largest connected component of the generated/loaded graph (so the realised `n` is a little
below the nominal `n` for sparse graphs; both are recorded: `n`, `n_nom`).

## Graphs  [`netgate/graphs.py`]
`er` G(n, d/(n-1)); `ba` Barabasi-Albert with m = round(d/2); `ws` Watts-Strogatz, k = 2 round(d/2), rewiring beta
(default 0.1); `sbm` K equal blocks, expected fraction `mix` of a node's edges leaving its block, mean degree d;
`rgg` random geometric graph with radius sqrt(d/(pi n)); `stanford3` (socfb-Stanford3, Network Repository) and
`egofb` (SNAP ego-Facebook), both undirected, no self-loops, LCC. Graph seeds are 1000, 1001, ... (confirmatory;
seeds < 1000 were used only while developing the code).

## Potential outcomes  [`netgate/outcomes.py`, class `Outcome`, `World`]
Y_i(z) = mu_i + b z_i + (1 + delta z_i) * gamma * S_i(z) + sigma * eps_i,   eps_i ~ N(0,1) iid per replicate.
Defaults: b=1, gamma=1, delta=0, sigma=1, covariate loading cov_sd=1, community-baseline sd comm_sd=0.5,
graph-smooth baseline sd smooth_sd=0 (`BASE` in `experiments.py`; E2/E5 override cov_sd/comm_sd/smooth_sd).
mu_i = cov_sd * x_i + comm_sd * u_{block(i)} + smooth_sd * h_i, with x_i ~ N(0,1) (the *observed* covariate),
u_k ~ N(0,1) one per block (planted blocks for `sbm`, Louvain communities otherwise), h = standardised W^3 of white
noise (all fixed once per graph instance, `World.__init__`).
Exposure shape S_i (`shape_fn`), with frac = (W z)_i, cnt = (A z)_i:
`frac` S=frac; `cnt` S=cnt/mean(deg); `twohop` S = 0.5 frac + 0.5 * share of treated among non-backtracking
2-step walks; `pow`/`pow2`/`pow3` S=frac^q (q = 2 / 2 / 3, `pow` takes `q`); `sqrt`; `sat` S=(1-exp(-kappa cnt))/(1-exp(-kappa deg_i)), kappa=0.5;
`thresh` S = rescaled logistic of frac, location 0.5, steepness 10; `dyn` (linear-in-means dynamics, T rounds,
m_0=0, m_{t+1} = mu + b z + gamma W m_t, Y = m_T + noise; no `delta`).
**Target** (`World.tau`): tau = mean_i [Y_i(1) - Y_i(0)] of the noiseless potential outcomes, evaluated exactly on the
graph instance. For every shape except `dyn`, tau = b + gamma (1 + delta); for `dyn` it is computed numerically.
The noise-free baseline mu cancels in tau.

## Designs  [`netgate/designs.py`]
`("bern", p)`: iid Bernoulli(p). `("clus", p, res)`: Louvain communities of the *true* graph at resolution `res`
(networkx, seed = graph seed) are assigned to treatment iid with probability p. Replicates where z is all-0 or all-1
are skipped. Every estimator in a replicate sees the same z, y (paired comparison).

## Estimators  [`netgate/estimators.py`]
All GATE estimates are "fit a model on (z, graph features, covariate x), predict every unit under z=1 and z=0
(features recomputed for the all-treated / all-control assignment), average the difference". Features
(`feats`) are computed on the analyst's graph `gh`: frac = W z, cnt = A z / mean(deg), frac2 = non-backtracking
2-hop treated share, ld = log(deg), x covariate.
- `dm`: mean(y | z=1) - mean(y | z=0) (no-interference estimator).
- OLS specifications (`SPECS`; GATE = (mean of X(1) - mean of X(0)) beta-hat):
  `reg_frac` [1, z, frac] (Chin 2019 style); `reg_cnt` [1, z, cnt]; `reg_int` [1, z, frac, z*frac];
  `reg_quad` [1, z, frac, frac^2, z*frac]; `reg_cubic` [1, z, frac, frac^2, frac^3, z*frac, z*frac^2];
  `reg_2hop` [1, z, frac, frac2]; `reg_cov` [1, z, frac, x, ld]; `reg_deg` [1, z, frac, ld, frac*ld, z*ld].
- `reg_sel`: greedy forward selection (<= 5 additions, 0.5% relative CV-MSE improvement threshold, 5 random folds)
  from {cnt, frac2, frac^2, frac^3, z*frac, z*frac^2, ld, z*ld, frac*ld, x, sqrt(frac)} on top of [1, z, frac];
  `reg_sel_nterms` = size of the selected model, `reg_sel_cv` its CV MSE.
- `ridge`: RidgeCV (alphas 1e-3..1e3, 13 values) on standardised [z, frac, cnt, frac2, frac^2, frac^3, z*frac,
  z*frac^2, ld, z*ld, frac*ld, x]; GATE by counterfactual prediction.
- `gbm`: sklearn HistGradientBoosting (150 iterations, lr 0.1) on [z, frac, cnt, frac2, ld, x] (E3 only).
- `refex`: ReFeX-LASSO-lite after Han & Ugander (2023): two rounds of recursive neighbourhood aggregation
  (mean = W v, scaled sum = A v / mean deg) of {z, ld}, pruning of columns correlated > 0.95, LASSO (5-fold CV)
  with z left unpenalised (Frisch-Waugh), post-selection OLS refit, counterfactual features recomputed.
  It is a lite re-implementation, not the authors' code. `refex_nsel` = number of selected features.
- `oracle`: OLS on the *true* exposure features (true graph, true shape S_i, plus z*S if delta != 0, plus x if
  cov_sd > 0; for `dyn`: [1, z, W z, ..., W^{T-1} z]). Separates estimation error from misspecification error.
- `ht1.0`, `ht0.75`: Hajek estimator for the exposure contrast {z_i=1 and frac >= q} vs {z_i=0 and frac <= 1-q},
  weights = inverse Monte-Carlo exposure probabilities under the design (M=1500 draws, analyst graph);
  NaN if fewer than 2 units are in either exposure class. q=1 is the full-neighbourhood exposure contrast
  (an unbiased GATE estimator in principle, but usually extremely high-variance or undefined at moderate degree);
  q=0.75 targets a different estimand and is biased for GATE by construction.
- Reported SEs (`<est>_hc`, `<est>_cl`): HC1 sandwich variance of the GATE linear functional; `_cl`: cluster-robust
  with clusters = Louvain communities (resolution 1) of the true graph. `reg_int_chin`: Chin (2019) variance with the
  design-expectation matrices estimated by Monte Carlo (300 draws), computed on the two-arm model y ~ 1 + frac per arm.
  Coverage = P(|estimate - tau| <= 1.96 SE).
- `<est>_cv`: 5-fold (random folds) cross-validated MSE of the estimator's outcome model on the experimental data
  (H4: does a held-out error reveal GATE error).
- Graph misspecification (`graph_err = drop/add`): the analyst's graph `gh` has a fraction `drop` of the true
  edges removed and `add * m` uniformly random spurious edges added (`graphs.perturb`); assignment, outcomes and
  the oracle use the true graph.

## Extrapolation distance  [`run.extrapolation_distance`]
`ext_dist` = mean over units of 0.5 [(1 - mu_i)/sd_i + mu_i/sd_i] where mu_i, sd_i are the mean and SD of the
neighbour treated fraction (W z)_i over 200 draws of the design (sd floored at 1e-3): the distance, in design-SD
units, from the experimental exposure distribution to the two counterfactual corners frac=0 and frac=1.
`ext_dist_med` is the median over units.

## Population-level extrapolation prediction  [`analysis/mechanism.py`]
Under Bernoulli(p) with delta = 0, z_i is independent of the neighbour fraction, so the population coefficient on z is
b and the GATE estimate of `reg_frac` / `reg_quad` / `reg_cubic` converges to b + gamma [P(1) - P(0)], where P is the
population least-squares polynomial of degree 1 / 2 / 3 in `frac` fitted to the shape S over the exposure distribution
the design generates: frac_i = Bin(d_i, p)/d_i, all units pooled, weighted by the graph's degree sequence. The predicted
relative bias is gamma [P(1) - P(0) - 1] / tau (tau = 2 at b = gamma = 1). `exact_bias` computes it from the binomial pmf
(shapes pow q, sat, thresh); `mc_bias` computes it as the pooled OLS of the noiseless outcome (baseline mu = 0) on the
estimator's own design matrix over M = 100 Bernoulli(p) draws on the real graph, which is the only way for `twohop`
(its second feature, the 2-step exposure, is omitted by reg_frac). No simulated outcome or estimator output enters the
prediction; it is compared with the observed per-instance bias (mean over replicates of (hat tau - tau)/|tau|).
Graph instances are rebuilt from the seeds (largest connected component, no Louvain step needed).

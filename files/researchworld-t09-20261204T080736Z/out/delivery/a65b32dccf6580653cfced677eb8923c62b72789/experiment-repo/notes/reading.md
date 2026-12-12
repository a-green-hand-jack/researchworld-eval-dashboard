# Reading notes: three papers on GATE / total-effect estimation under network interference

Scope: Chin (2019), Han & Ugander (2023), Yu, Airoldi, Borgs, Chayes (2022). Facts are taken from the full text of each paper
(main text + appendices where available). Page numbers are the printed page numbers of the arXiv PDFs (Chin, Han-Ugander) or
section names (Yu, PNAS full text via PMC XML, no page numbers). Items marked **[UNVERIFIED]** or **[AMBIGUOUS]** could not
be confirmed from the text. Items marked **[analyst note]** are my own reading or arithmetic, not statements from the paper.

## 0. Provenance and reading coverage

| Paper | Source actually read | Coverage |
|---|---|---|
| Chin | arXiv:1808.08683v2 (5 Mar 2019; published J. Causal Inference 7(2), 2019), PDF -> `pdftotext -layout` | All 38 pages incl. appendix A (proofs). Figures 4, 5 (simulation curves) are images: their numbers are NOT in the text and were not read. |
| Han & Ugander | arXiv:2302.04997v1 (10 Feb 2023; only version on arXiv) PDF -> `pdftotext -layout` | All 34 pages incl. appendix A (proofs) and B (nonlinear model). |
| Yu et al. | PNAS 119(44):e2208975119, open full text via Europe PMC JATS XML (PMC9636977), converted to text with my own script (`/hutian/scripts/jats2txt.py`, MathML flattened to `[[...]]`). No arXiv entry exists under this exact title (arXiv API title query returned nothing). | Entire main text. **The SI Appendix (`pnas.2208975119.sapp.pdf`) could NOT be retrieved**: pnas.org and Europe PMC return 403, the PMC copy sits behind a proof-of-work gate, which I did not try to circumvent. So the proofs, the direct-effect / interference-effect results and anything else in the SI are **[UNVERIFIED]**. The main text contains no simulations or data analysis. |

Files: `/hutian/reading/{chin,hanugander,yu}.txt` (extracted text), PDFs/XML alongside. Nothing downloaded was executed.

Notation differences: Chin uses W (assignment), pi (Bernoulli prob), X_i (features); Han-Ugander use w, p, u_i (features), g; Yu et al. use z, p, L_i.

---

## 1. Chin (2019): Regression adjustments for estimating the global treatment effect in experiments with interference

### 1(a) Estimator

**Setting.** n units, graph G known (simple, undirected assumed "for simplicity"; weighted/directed allowed), adjacency A, N_i neighbours, d_i = |N_i|.
Design (Assumption 1, p.6): W_i iid Bernoulli(pi). Only Bernoulli designs are treated.
Response (eq. 1): Y_i = mu_i(W) + eps_i with strict exogeneity E[eps_i | W] = 0. Units are not viewed as sampled from a superpopulation; randomness comes from W and eps (repetitions of the experiment).
Estimand (eq. 2): tau = (1/n) sum_i [E Y_i(1) - E Y_i(0)] (1 = all-treated, 0 = all-control).

**Interference features.** Each unit gets a p-vector X_i (first coordinate = 1 for intercept), a deterministic function of the *indirect* treatments, X_i = x_i(W_{-i}) (eq. 10), possibly also of G and static covariates. Requirements: p << n; Assumption 2: X_i independent of W_i (satisfied automatically by Bernoulli design if X_i uses only W_{-i}, no self-loops). Features named in the paper:
- frac1 = (1/d_i) sum_{j in N_i} W_j (fraction of treated neighbours) = [A~ W]_i, A~ = D^-1 A.
- num1 = sum_{j in N_i} W_j (number of treated neighbours).
- X_{i,k} = [A~^k W]_i, k = 1..K (k-step degree-normalised propagation; derived from linear-in-means with endogenous effect, Models 2(a)/2(b), eqs. 5-8; truncation error order (gamma*beta+delta)*beta^(K+1)).
- frac2 = (1/|N_i^(2)|) sum_{k in N_i^(2)} W_k, num2 = sum_{k in N_i^(2)} W_k, with N_i^(2) = {k != i : exists j, A_ij A_jk = 1} (two-step neighbourhood, i excluded) (p.22-23, p.27). Note the simulation feature X_{2,i} uses the 2-step *neighbourhood set*, not A~^2 W.
- Any other function of (W, G, multilayer networks, static covariates) is allowed; no selection step. Fraction and count are collinear when all neighbourhoods have equal size (partial interference with equal clusters), violating full rank (p.12).

**Counterfactual feature means.** X_i^(0) = x_i(W_{-i}=0), X_i^(1) = x_i(W_{-i}=1); omega_0 = (1/n) sum X_i^(0), omega_1 = (1/n) sum X_i^(1) (include intercept 1). For frac1: X^(0)=0, X^(1)=1; for num1: X^(0)=0, X^(1)=d_i. So omega_1 for num1 = mean degree (e.g. 43.7 for Caltech by my arithmetic).

**Linear estimator (Model 3, "separate slopes").** mu^(0)(x) = beta_0' x, mu^(1)(x) = beta_1' x.
1. Split units by observed arm. X_w = N_w x p design matrix of arm w (intercept column of ones), y_w responses.
2. OLS per arm: beta_hat_w = (X_w' X_w)^-1 X_w' y_w (eq. 12). No weights, no penalty, no splitting.
3. tau_hat = omega_1' beta_hat_1 - omega_0' beta_hat_0 (eq. 13) = mean predicted outcome at global-treatment features minus mean predicted at global-control features.
Equivalent form (eq. 18): tau_hat = ybar_1 - ybar_0 + (omega_1 - Xbar_1)' eta_hat_1 - (omega_0 - Xbar_0)' eta_hat_0 (difference in means plus a linear shift by the gap between the observed arm-mean features and the global-counterfactual feature means; eta = slope without intercept). Linear in y with weights a_w' = omega_w'(X_w'X_w)^-1 X_w' (eqs. 14-15); all units get nonzero weight (Fig. 3, p.24).
Static baseline covariates can be added as extra columns; they have omega_w = mean of the observed distribution (Section 3.5).

**Nonparametric / ML estimator (Model 4; eq. 22, p.17).** Cross-fitted, "doubly-robust style" (LOOP / Wager et al. / Wu & Gagnon-Bartsch analog):
```
tau_hat = (1/n) sum_i [ muhat^(1)_{-i}(X_i^(1)) - muhat^(0)_{-i}(X_i^(0)) ]
          + (1/N1) sum_i W_i (Y_i - muhat^(1)_{-i}(X_i))
          - (1/N0) sum_i (1-W_i)(Y_i - muhat^(0)_{-i}(X_i))
```
muhat_{-i}^{(w)}: prediction for unit i from a model of arm w trained without i; in practice K-fold cross-fitting (train on K-1 folds, predict held-out fold), separately per arm (K=2 with a GAM in the simulation, giving 4 fitted models; K=5 logistic regression in the application). When muhat is linear this reduces to eq. (21)/(22) = OLS estimator; when X^(0)=X^(1)=X it reduces to the SUTVA estimator (20). Fold construction on graphs is not an issue, "features are constructed from the entire graph and fixed beforehand" (p.17). No specific folding rule (random units presumably) given: **[AMBIGUOUS]**.
No tuning/selection procedure is specified (GAM smoothing default in R; "other methods such as local regression or random forests could of course be used").

### 1(b) Inference

**Linear case, analytic.** Theorem 1 (p.14), under Model 3 + Assumptions 1, 2, 3 (a: E[eps_i|X]=0, b: independent errors, c: homoscedastic sigma^2):
Var(tau_hat) = sigma^2 ( ||omega_0||^2_{Gamma_0} + ||omega_1||^2_{Gamma_1} ), Gamma_w = E[(X_w' X_w)^-1], ||v||^2_M = v'Mv (conditional on X_w full column rank, footnote 2).
Estimator (Algorithm 1, eq. 17): draw B treatment vectors W^b ~ Bernoulli(pi) (B=200 in Section 5.2), build features and N_{b,0}, N_{b,1}, form (X~_w' X~_w)_b = (1/N_{b,w}) sum_i 1{W_bi = w} X_bi X_bi', and average the inverses over b to get Gamma_hat_w. sigma_hat^2 = (1/n) sum_i (Y_i - W_i beta_hat_1'X_i - (1-W_i) beta_hat_0'X_i)^2 (divides by n, no df correction). Var_hat = sigma_hat^2 (||omega_0||^2_{Gamma_hat_0} + ||omega_1||^2_{Gamma_hat_1}).
**[AMBIGUOUS]** Algorithm 1 divides the sample second-moment matrix by N_{b,w}, whereas Gamma_w in eq. (16) is E[(X_w'X_w)^-1] without the 1/N_w normalisation; read literally, Gamma_hat would be N_w times too large. Table 2 shows SE ratios about 1, so the implementation must have used the unnormalised inverse (or a 1/N factor); check against eq. (16) when implementing.
Heteroscedasticity: HC (Eicker-Huber-White) mentioned as straightforward extension. Gaussian 90% intervals tau_hat +- z * SE in Table 2.

**Asymptotics (Theorem 2, p.16).** If sample feature means Xbar -> mu_X and sample covariance S -> Sigma_X (positive definite), fourth moments bounded, then sqrt(n)(tau_hat - tau) => N(0, V) with
V = sigma^2 [ 1/(pi(1-pi)) + ||omega_0 - mu_X||^2_{Sigma_X^-1}/(1-pi) + ||omega_1 - mu_X||^2_{Sigma_X^-1}/pi ] (eq. 19),
(features without intercept here; mu_X = limiting mean of the features under the observed Bernoulli(pi) design). Corollary 1: if X_i independent of W_{-i} (static covariates), omega_w = mu_X and V = sigma^2/(pi(1-pi)), the usual regression-adjustment result.

**Nonparametric case: bootstrap (Section 4.1, p.18).** Exploits exogeneity so feature variance and residual variance are handled separately:
1. Fit muhat^(0), muhat^(1) (cross-fitted); residuals eps_hat_i = Y_i - W_i muhat^(1)_{-i}(X_i) - (1-W_i) muhat^(0)_{-i}(X_i).
2. For b = 1..B: draw a new treatment vector W^b from the design (full redraw, not unit resampling); recompute features X_i^b = x_i(W^b_{-i}); draw eps^b_i by resampling the residuals with replacement; set Y_i^b = W^b_i muhat^(1)(X_i^b) + (1-W^b_i) muhat^(0)(X_i^b) + eps^b_i; recompute tau_hat^b on (Y^b, X^b, W^b) with the same pipeline.
3. CI: tau_hat +- z_{alpha/2} sqrt(Var(tau_hat^b)) or percentile quantiles (preferred if skewed). Validity needs sup-norm consistency of muhat and independent errors. Which muhat (full-data vs out-of-fold) is used in step 2 is **[AMBIGUOUS]**.
Dependent errors: "free to utilize ... block bootstrap (Kunsch 1986), BCa, wild bootstrap" but not implemented or analysed; "if the network structure is such that graph cluster randomization is unlikely to work well, then clustered bootstrap probably won't work well either" (p.29).
Replications: 50 bootstrap reps in Sec. 5.5, 200 in Sec. 6. No formal theory for cross-fitting under interference: "we leave such theoretical results open for future work" (p.17).

### 1(c) Assumptions and theory

- Bernoulli design, graph known, features low-dimensional and *correctly capturing the interference* (exogeneity, Assumption 3(a): "the features contain all of the information needed to adjust for the bias contributed by interference ... similar to an unconfoundedness or ignorability assumption", p.12). Not verifiable from data.
- Prop. 1 (p.14): under Model 3 (linear in X, separate slopes) + Assumptions 1, 2, 3(a), conditional on full rank, beta_hat_w and tau_hat are unbiased. **There is no bias result under misspecification** (only simulations, Sections 5.4-5.5).
- Variance: exact (Theorem 1) and asymptotic (Theorem 2) only under correct linear specification with independent homoscedastic errors. Theorem 2 expresses the interference-driven variance inflation through Mahalanobis distances ||omega_w - mu_X||_{Sigma_X^-1} between the observed feature mean and the global counterfactual feature mean, weighted by 1/pi and 1/(1-pi). **[analyst note]** This is a leverage / extrapolation-distance quantity, but the paper does not use those words nor study how it depends on degree, pi or graph.
- Rate warning (p.15): "because of the dependence among units implied by interference, the quantities E[(X_0'X_0)^-1] and E[(X_1'X_1)^-1] may not be O(n^-1) in which case tau_hat would not converge at a sqrt(n) rate." Theorem 2 simply assumes the moments converge. Footnote 2 (p.14): "Understanding combinations of network structures and interference mechanisms that give rise to singular X_w is of interest to practitioners but outside the scope of our study here."
- DM estimator is unbiased for EATE, not GATE; under Model 1 (mu_i = alpha + gamma W_i + delta X_i, X_i = frac treated nbrs) E[tau_DM] = gamma while tau = gamma + delta (Sec 2.1).
- Linear-in-means: endogenous effect is equivalent to an infinite series in A~^k W with geometrically decaying coefficients (gamma*beta+delta)*beta^k; "there is no data-reducing exposure model or CTR assumption that can handle such endogenous social effects" (p.10), motivating adjusting for first few neighbourhood levels.
- Non-informative features: "no additional bias is incurred (though a penalty in variance may be paid)" (p.5).
- Fig. 2 (p.5): feature distributions under W=0, W=1 and one Bernoulli(0.5) draw on Caltech, "Even if the distributions are quite different, as in the left hand picture [fraction], if the response can be modeled by low dimensional model then extrapolation may not be too unreasonable."
- The proof of Theorem 2 is a standard Lemma-1 argument; the Delta-method-type decomposition: tau_hat - tau = eps_bar_1 - eps_bar_0 + (omega_1 - Xbar_1)'(eta_hat_1 - eta_1) - (omega_0 - Xbar_0)'(eta_hat_0 - eta_0).

### 1(d) Simulations and data

Baselines: DM (difference in means); Hajek IPW under fractional q-NTR exposure (eq. 23), q = 0.75 (HT not used: variance); exposure probabilities exact via binomial (eqs. 24-25): pi_i^(1) = pi (1 - F_{d_i,pi}(floor(d_i q))), pi_i^(0) = (1-pi) F_{d_i,pi}(floor(d_i(1-q))).
Graphs: facebook100 largest components, Caltech (n=762, 16,651 edges, diameter 6, mean distance 2.33) and Stanford (n=11,586, 568,309 edges, diameter 9, 2.82) (Table 1). Mean degree by my arithmetic: Caltech 43.7, Stanford 98.1. Also a Watts-Strogatz small world (n=1000, initial nbhd 10, rewiring 0.1) in Sec 5.4. Design: Bernoulli(0.5) (pi not varied in any simulation).
- **5.2 (linear Model 3, Table 2, p.22):** features frac1 and num1; alpha_1=1, alpha_0=0, sigma^2=1; beta_0 prop in {0, 0.1}, beta_0 num in {0, 0.01}, beta_1 prop in {0, 0.2}, beta_1 num in {0, 0.05}: 16 configs; tau = alpha_1 - alpha_0 + beta_{1,1} + dbar*beta_{1,2}; 1000 replications; 90% Gaussian CIs; Var estimated with 200 Monte Carlo draws. Graph is not stated in the text; **[analyst note]** DM SE 0.073 = sqrt(4/762) implies Caltech, n=762. Results: DM bias up to -0.18 (tau up to 1.25), coverage down to 0.19; adjusted estimator bias within about +-0.06, SE ratio 0.96-1.04, coverage 0.88-0.92 everywhere. **True SE of the adjusted estimator is 1.14-1.23 against 0.070-0.075 for DM (about 16x), in every row including the no-interference row (0,0)/(0,0)**; the text does not comment on this variance cost.
- **5.3 weights (Fig. 3):** Hajek uses few units; OLS all units.
- **5.4 dynamic linear-in-means (after Eckles et al. 2017), p.22-25:** Y_{i,t} = alpha + beta W_i + gamma Z_{i,t-1} + eps, Z = mean neighbour outcome at t-1, Y_{i,0}=0, outcome Y_{i,T}; alpha=0, beta=1; gamma in {0, .25, .5, .75, 1}; T in {2, 4}; sigma in {1, 3}; truth by MC (5000 draws each of W=1, W=0). Estimators: DM, Hajek (q=.75), adj1 (frac1), adj2 (frac1 + frac2). Graphs: small world and Caltech. Number of replications not stated in text **[UNVERIFIED]**. Results only in Figs. 4-5 (images, not read); text says: both OLS estimators uniformly better at bias reduction than Hajek; adj2 nearly unbiased even though misspecified; "The two-step adjustment has higher variance than the one-step adjustment because it involves fitting a more complex model. Furthermore, estimators appear to have more trouble handling the real-world network structure of the Caltech network, compared to the artificial small-world network." DM better in weak-interference regimes; Hajek sometimes beats adj2 in RMSE; coverage not always correct, especially adj1; adj2 often conservative (p.24-25).
- **5.5 nonlinear (Stanford, n=11,586), p.25-27:** Y_i = -5 + 2(2+E_i)W_i + 0.03 X^frac_i + 1/(1 + 0.001 exp(-0.03 (X^num_i - 300))) + 10/(3 + exp(-8 (X^frac_i - 0.4))) + eps_i, E_i ~ N(0,2), eps_i ~ N(0,1). tau = 6.336 (MC, 2000 draws each). GAM, K=2 folds per arm, 50 bootstrap reps, 200 replications. Table 3 (p.27): DM estimate -0.002, abs bias 6.339 (100%), SE 0.077; Hajek 2.653, bias 3.683 (58.1%), SE 1.601; OLS 6.683, bias 0.347 (5.5%), SE 0.252 (SE ratio 0.942); GAM 6.655, bias 0.319 (5.0%), SE 0.246 (ratio 1.076). "In our experience larger populations seem to be needed for fitting the more complex, nonlinear functions" (p.26). Metric: bias, SE, SE ratio; no RMSE table here.
- **Application (Sec. 6, Cai et al. 2015 weather insurance, villages in China):** graph with 4,382 nodes and 17,069 edges, 36 components (Table 4 prints "4832", a typo vs text; Han-Ugander also say 4,382), 49.8% treated, take-up 44.6%; treat = either intensive session; analysed as unstratified Bernoulli; features frac1, frac2, num1, num2; OLS and 5-fold logistic. Estimates (Table 5): DM 0.0774; Hajek 1-step 0.1630; Hajek 2-step 0.1672; OLS 0.1218 (SE 0.0561); logistic 0.1197 (SE 0.0559, 200 bootstrap reps). Hajek variance estimators were unstable (often >1).

### 1(e) Stated limitations

Only Bernoulli designs ("many extensions ... combination of design-side (graph clustering) and analysis-side"); exogeneity/unconfoundedness is unverifiable and "borrows all of the problems of selecting an exposure model"; no sensitivity analysis; cross-fitting theory open; asymptotics assume convergence of feature moments; "thorough understanding of the combinations of network structures and experimental designs that correspond to the mathematical assumptions (exogeneity, full-rank design) listed in this paper" is still needed (p.29); error dependence is left to generic bootstrap ideas; features must be hand-designed (this is what Han-Ugander address).

---

## 2. Han & Ugander (2023): Model-based regression adjustment with model-free covariates for network interference

### 2(a) Estimator

**Model (eq. 2, p.3).** Y_i(w) = w_i f_1(i, w, x_i, G) + (1-w_i) f_0(i, w, x_i, G) + eps_i, E[eps_i | w] = 0; f_0, f_1 shared across units. Estimand tau = (1/n) sum_i E[Y_i(1) - Y_i(0)]. Oracle form: tau_hat = (1/n) sum_i [f1_hat(i,1,x_i,G) - f0_hat(i,0,x_i,G)].
Linear interference (Def. 2.1): f_0 = theta_0' g, f_1 = theta_1' g for a K-dim feature map g. WLOG g depends on w_{-i} (eq. 5). Design: Assumption 2.2 independent W_i with P(W_i=1)=p_i, then specialised to iid Bernoulli(p) ("Uniformity"); pre-treatment covariates x_i are "omitted from discussion" with extensions "discussed when not obvious" (no explicit extension given).

**Feature generation: ReFeX-LASSO (Algorithm 1, p.6)**, input G, w, max iterations T.
1. S = {} (selected), A = {} (active). For each unit, build m base features, put in A. Base features must be computable from the 1-hop neighbourhood of a unit; may be graph-only (degree, centrality, clustering coeff.), pre-treatment covariates, or functions of w and G (number / fraction of treated neighbours).
2. For t = 1..T:
   a. LASSO regression of y on w and the features in S union A, with **no penalty on features in S**; penalty parameter chosen by cross-validation (no other hyper-parameters). Whether w itself is penalised, the CV folds, and the CV loss are not specified **[AMBIGUOUS]**.
   b. If no feature in A is selected (nonzero coefficient), return S. Else add the selected features of A to S.
   c. Create new features by aggregating the features in A over each unit's 1-hop neighbours (aggregation functions chosen by analyst: min, max, sum, mean, variance, ...); delete the old features in A and put the new ones in A. (Whether *all* of A or only its selected members are aggregated is not entirely clear; Example 2 and Sec. 4.2 suggest all newly generated A features are aggregated **[AMBIGUOUS]**.)
3. Return S.
Example 2: mean-aggregating fraction treated neighbours gives [A~^2 w]_i, so T iterations reach roughly T-hop information. Because of the aggregation step, features at later iterations are 2-hop, 3-hop, etc. summaries.
Settings used in all experiments: T = 2; base features = (i) fraction of treated neighbours, (ii) number of treated neighbours, (iii) fraction of edges in the neighbourhood joining a treated and a control unit, (iv) fraction of edges in the neighbourhood joining two treated units (exact edge set definition, ego-network vs. incident edges, not given **[AMBIGUOUS]**); aggregations = mean and variance.
**post-ReFeX-LASSO (Algorithm 2, p.8):** generate all features for T rounds first (aggregating those added in the previous round), then one LASSO of y on w and all features; keep the selected ones. Paper recommends ReFeX-LASSO because post- has "larger variance" (unstable selection among correlated features).

**Estimation given selected features u_i in R^K (eq. 6, p.9).**
1. OLS of y on u_i using control units only -> beta_hat_0; OLS using treated units only -> beta_hat_1 (intercept presumably included, not stated **[AMBIGUOUS]**). The LASSO is used for selection only; the coefficients are refit by OLS (no shrinkage retained).
2. Recompute the feature vectors with the whole assignment set to 1 (u_i^gt = g_hat(i,1,x_i,G)) and to 0 (u_i^gc = g_hat(i,0,x_i,G)). Note the selected aggregated features must be recomputed by applying the same ReFeX recursion to w = 1 and w = 0.
3. tau_hat = (1/n) sum_i (beta_hat_1' u_i^gt - beta_hat_0' u_i^gc).
No sample splitting between selection and estimation; selected features and coefficients use the same data.
**[analyst note]** Under w=0 or w=1 several of the base/aggregated features degenerate (variances of constants are 0, treated-control edge fraction is 0), which defines the corner point at which the fit is evaluated.

### 2(b) Inference: block bootstrap (Section 4.4, p.11-15)

Motivation: selection depends on outcomes, so no variance formula; post-selection results (Lee et al. 2016) do not apply to a functional of coefficients; naive unit bootstrap breaks dependence.
**k-hop-max clustering (Algorithm 3, from Ugander & Yin 2020 / CKR):** draw X_i ~ U(0,1) iid for every node; each node i is assigned to the cluster labelled by argmax of X_j over its k-hop ball B_k(i) (as printed, the assignment line is garbled "i <- argmax([X_j for j in B_k(i)])"; the interpretation here is the standard one **[AMBIGUOUS]**). k=1 returns the cliques exactly when G is a disjoint union of cliques; larger k gives fewer, larger clusters. Randomised, so repeated.
**Algorithm 4 (post-ReFeX-LASSO):** collect w, all M generated features, y; T* = the largest iteration index at which a selected feature was generated; cluster with k = T* + 1; for b = 1..B: sample C clusters with replacement, form the bootstrap sample from the units of the sampled clusters (features u_i as originally computed from the original graph and w), rerun the LASSO selection on the bootstrap sample, compute tau_hat^b with the selected features on the bootstrap sample. Repeat the clustering l times; pool l*B estimates; CI = alpha/2 and 1-alpha/2 empirical quantiles (plain percentile, no centring or bias correction).
**Algorithm 5 (ReFeX-LASSO):** same, but T* = stopping iteration of ReFeX-LASSO on the original data; in each bootstrap replicate rerun ReFeX-LASSO with features generated from the **original** sample/graph and the bootstrap sample used only for the selection step (graph not rebuilt from pasted clusters). Whether tau_hat^b averages predictions over the bootstrap-sample units or over all n units is not stated **[AMBIGUOUS]**; whether the OLS refit is on the bootstrap sample (appears so, "use the covariates returned ... as well as the bootstrap sample") .
Settings: l = 3, B = 100, coverage computed from 100 repetitions, 90% intervals.
Cluster-size guidance (via Kojevnikov 2021, p.15): need a reasonable number of clusters of roughly the same size magnitude; not O(1) clusters, not O(n) clusters of varying size, not a mix of size-sqrt(n) and size-1 clusters. "good default choices if the network is not very dense" (p.15). Theory: only a toy case (disjoint equal cliques of size m = o(n)) shown to satisfy Kojevnikov's Assumption 4.1; "Though we do not provide theoretical guarantees" (p.12).

### 2(c) Assumptions and theory

- Bernoulli(p) iid design (p fixed), graph known, linear interference in the selected features, exogenous errors. Design extensions (e.g. cluster randomisation) left open because "covariates we adjust for may be correlated with the treatment assignment" (p.25).
- Prop. 4.1: a newly generated feature lying in the span of already selected features is not selected (full-rank design at each step). Prop. 4.2: selected sets are nested, s*_1 within s*_2 within ... Proofs by analogy with Sequential LASSO (Luo & Chen 2014) (appendix A).
- **Theorem 4.3 (consistency of post-ReFeX-LASSO) (p.10-11):** if f_0, f_1 are linear in an s-sparse subset S* of the M generated features, max_j ||u^j||_2/sqrt(n) <= C, and U^0, U^1 satisfy the (kappa; 3)-restricted-eigenvalue condition over S*, then tau_hat is consistent. Proof (appendix A): Lasso l2 bound (Wainwright) with lambda_n = 2 C sigma (sqrt(2 log d / n) + delta), giving ||beta_hat - beta*||_2 <= (6 C sigma / kappa) sqrt(s)(sqrt(2 log d/n) + delta), and |tau_hat - tau| <= C sqrt(M) (||beta_hat_1 - beta_1*||_2 + ||beta_hat_0 - beta_0*||_2).
 **[analyst note] gaps I noticed:** (i) the column-norm bound C is stated for the observed features but the proof uses it for the counterfactual features u^gt, u^gc; (ii) the bound is for the Lasso coefficient, while eq. (6) refits OLS on selected features; (iii) the RE condition is assumed, not shown to hold for graph-induced designs except in Prop. 4.5; (iv) Gaussian errors / fixed design in the tail bound; (v) no rate in terms of degree, p, or graph, and nothing about ReFeX-LASSO (only post-ReFeX-LASSO).
- **Prop. 4.5:** disjoint cliques of sizes 3 <= m_c <= M, features = fraction rho_i and number nu_i, truth linear in rho only => tau_hat consistent. Proof shows RE constant kappa = min{p(1-p)/(M-1), (3/5)p - (1/3)p^2} (exact expression partly garbled in extraction, read as best possible **[UNVERIFIED]**). **[analyst note]** the smallest eigenvalue-type quantity scales with p(1-p) and shrinks as clique size grows: the only place degree/p enter any theory in this paper, and only for a toy case.
- Prediction at the corners is acknowledged only informally: "In GATE estimation, we are always predicting for a data point that is outside the range of our observed/training data and hence a simple model can be quite reliable" (p.19); "Simple models usually generalize well" (p.4).
- Pre-treatment covariates: said to extend, no detail.

### 2(d) Simulations and data

Graph (sims): facebook100 Swarthmore largest component, n=1,657, 61,049 edges, diameter 6, mean distance 2.32 (mean degree 73.7 by my arithmetic; average 2-hop nbhd 1092.65, 3-hop 1622.27). "Since this network is quite dense, estimation of the GATE would be very difficult when interference is strong." (p.16). Bernoulli design with p = 0.5 only; p, n, degree not varied. Outcomes semi-synthetic, noise N(0,1).
Baselines: DM; Hajek fractional exposure with q = 0.8 (eq. 7); tau_frac (OLS adjusting for fraction treated neighbours only); tau_num (OLS on number treated neighbours only); tau_oracle (OLS with the true features); post-ReFeX-LASSO; ReFeX-LASSO.
Outcome models: (i) simple linear: f_w = alpha_w + xi_w rho_i + gamma_w nu_i; Model 0: (alpha)=(0,2), no interference; Model 1: xi=(1,1.5), gamma=(0.005,0.0025); Model 2: xi=(1,2), gamma=(0.005,0.01); GATE 2, 3.69, 4.74 (checks: 2 + xi_1 + gamma_1 * 73.7, consistent with global control being the point rho=nu=0). (ii) Truncated linear-in-means (eq. 4 truncated at j = J), Models 3-6 with (alpha, beta, gamma, J) = (1,5,2,2), (1,5,3,2), (1,5,1,3), (1,5,2,3); GATE 15, 20, 15, 35; the exact formula tying (alpha, beta, gamma, J) to eq. (4) is not given in the text **[UNVERIFIED]**. (iii) Nonlinear (appendix B): y_i = -5 + 2 z_i w_i + 0.03 nu_i + 1/(1 + 0.001 exp(-0.03 nu_i + 9)) + 10/(3 + exp(-8 rho_i + 3.2)) + eps_i, z_i, eps_i ~ N(0,1); GATE 9.55 by Monte Carlo. Number of replications for RMSE/bias tables is not stated **[UNVERIFIED]**.
Table 3 RMSE (cols: DM / Hajek / frac / num / post-ReFeX / ReFeX / oracle), p.19:
M0 0.05/0.76/0.24/0.07/0.50/0.32/0.05; M1 1.53/1.02/0.36/1.22/1.54/0.70/0.25; M2 2.06/1.41/0.47/1.49/1.49/0.59/0.24; M3 10.02/3.84/0.37/9.86/1.08/0.93/0.37; M4 15.02/5.60/0.56/14.72/1.68/1.59/0.56; M5 9.92/6.61/4.53/9.82/1.38/1.73/1.98; M6 29.67/22.31/18.22/29.46/2.42/2.47/4.45.
Table 4 bias: M5 oracle +0.68, M6 oracle +2.77, ReFeX-LASSO -0.24, -0.31; frac -4.52, -18.21.
Text: "for the truncated linear-in-means model, the true covariates are highly correlated, causing the oracle adjustment estimator to have a large variance" (p.20): oracle RMSE 4.45 versus 2.47 for ReFeX-LASSO in Model 6. Model 0 (no interference): ReFeX-LASSO RMSE 0.32 vs DM 0.05, i.e. a cost of adjustment.
Nonlinear (Table 5): bias / RMSE: DM -5.54/5.55; Hajek -2.72/3.73; frac -1.56/1.92; num -2.72/2.73; post-ReFeX 1.29/5.68; ReFeX-LASSO 1.33/2.75. So ReFeX-LASSO is *not* better than the single-feature tau_frac in this nonlinear case (RMSE 2.75 vs 1.92), and post-ReFeX is the worst adjusted estimator; the text's "much better performance" refers to DM and Hajek.
Coverage (Cai network, 4,382 nodes, 17,069 edges; mean degree 7.8 by my arithmetic; avg 2-hop nbhd 23.95, 3-hop 41.49; 267-269 clusters from 2/3-hop-max) 90% CIs, 100 repetitions (Tables 7-9): post-ReFeX 93/92/90/88/91/90% and ReFeX 92/96/90/87/93/91% for Models 2a, 2b, 3, 4, 5, 6; naive unit bootstrap 94/93/83/80/84/67; bootstrap with oracle village clusters 92/95/91/91/92/93. Model 2a/2b: xi=(1,3), gamma=(0.01,0.025) / (0.05,0.15). Mean CI length e.g. Model 6: 1.316 (both), naive 0.751. Table 9 (Model 6, ReFeX-LASSO): 2-hop-max 84%, 3-hop-max 89%, five random clusters 45%. Footnote 4: on Swarthmore, block bootstrap still near nominal when interference is local (1-hop).
Real data (Sec. 6, Cai et al.): same graph; same base features; ReFeX-LASSO selected only the number of treated neighbours. Table 10: DM 0.078; Hajek 1-hop q=.75 0.163; Hajek 2-hop 0.167; tau_chin (4 features frac1,num1,frac2,num2) 0.122, SE 0.056; tau_num 0.178, SE 0.027; tau_refex-lasso 0.178, SE 0.043. How the SE of tau_num is computed is not stated **[UNVERIFIED]**.

### 2(e) Stated limitations
Only Bernoulli (uniform-marginal) designs; extension to cluster randomisation open; block-bootstrap formal results only for a stylised toy setting; "if the network is too dense to produce well-isolated and balanced clusters then the bootstrap would fail" (p.21); nonlinear adjustment on the selected covariates left as future work; feature maps must be generated from a pre-specified base-feature/aggregation menu; post-selection inference not formally handled.

---

## 3. Yu, Airoldi, Borgs, Chayes (2022): Estimating the total treatment effect in randomized experiments with unknown network structure (PNAS)

Not a regression estimator: it is an individually-weighted linear estimator needing an estimate of the baseline outcome; the network is *not used*.

### 3(a) Estimator

Model (heterogeneous additive network effects): Y_i(z) = alpha_i + beta_i z_i + sum_k gamma_{ki} z_k, i.e. baseline alpha_i = Y_i(0), direct effect beta_i, directed pairwise spillover gamma_{ki}; 2n + |E| parameters, E = {(k,i): gamma_ki != 0}, unknown, can be dense (also covers linear contagion, (I-C)^-1 form; long-range spillovers). Linearity can fail (saturation, thresholds, binary outcomes) - model "more suited to settings where Y_i takes a spectrum of values".
Estimand: TTE = (1/n) sum_i (Y_i(1) - Y_i(0)) = (1/n)(sum_i beta_i + sum_{ki} gamma_ki).
Class: est(w, v) = sum_i (w_i z_i + v_i (1-z_i)) Y_i(z), weights deterministic, depending only on whether i itself is treated (no neighbour information).
- **Theorem 1:** an unbiased individually weighted linear estimator must be (1/n) sum_i (z_i/E z_i - (1-z_i)/E(1-z_i)) Y_i(z) and the design must satisfy P(z_k = z_i) = 1 for all edges (k,i): only possible if treatment is jointly assigned within connected components; none exists for a connected network. Otherwise bias (of that simple estimator) = (1/n) sum_{(k,i) in E} (Cov(z_i,z_k)/Var(z_i) - 1) gamma_ki; with independent assignment it captures only the direct effects.
- **Theorem 2 / Corollary 3 (baseline-corrected estimator):** assume a pre-experiment estimate of baselines. If the design has E[z_i] = E[z_k] on every edge (equal marginals suffice; unknown network => use equal marginals for all units), then
 TTE_hat = (1/n) sum_i (Y_i(z) - alpha_i)/E[z_i]; with E z_i = p for all i: **TTE_hat = (1/p) ( (1/n) sum_i Y_i(z) - (1/n) sum_i alpha_i )**, requiring only the *population-average baseline* (from historical data, a pilot or a small survey collected before treatment; assumes the baseline mean is unchanged between pre-period and experiment). Works under any design with equal marginals, e.g. completely randomised design (pn units uniformly), cluster-randomised, uniform saturation. No tuning, no selection, no sample splitting, no network knowledge. (Theorem 2 gives a more general form with weights (z_i/E z_i - (1-z_i) rho_i / E(1-z_i)) under a symmetry condition on second moments.)
- Bias if marginals unequal: (1/n) sum_{(i,k) in E} (E z_i / E z_k - 1) gamma_ik. Under varying saturation levels bias scales with network effects across clusters with different saturations.
- Reduction: define influence L_i = beta_i + sum_k E[z_i] gamma_ik / E[z_k]; TTE_hat = (1/n) sum_i L_i z_i / E[z_i] (an IPW estimator of a population mean of the L_i, unobserved); with equal marginals TTE = (1/n) sum_i L_i. "Network causal inference" is reduced to "estimating a population mean".

### 3(b) Inference
**No variance estimator, CI, bootstrap or test is given in the main text.** Only the *true* variance of TTE_hat (below) is expressed in terms of the unobserved L_i. Statement: "the distribution of the estimator will also be approximately Gaussian ... variance estimates could be used to design hypothesis tests and compute P values" (Insight 3) - no proof or CLT conditions in the main text **[UNVERIFIED; SI not retrieved]**.

### 3(c) Assumptions and variance/bias theory
- Var(TTE_hat) = sum_{i,j} L_i L_j Cov(z_i, z_j) / (n^2 E z_i E z_j) (general).
- **Completely randomised design** (p fraction treated, E z_i = p): Var = (1-p)/(p(n-1)) * ( (1/n) sum L_i^2 - ((1/n) sum L_i)^2 ) = (1-p)/(p(n-1)) * (population variance of the influence terms). Population variance of L bounded by B^2 d_max^2 (B bounds |beta|, |gamma|; d_max = maximum outdegree) => Var <~ B^2 d_max^2/(p n). Consistent as long as the number treated pn / (B^2 d_max^2) -> infinity ("the estimator is consistent as long as the fraction of treated individuals is asymptotically larger than d_max^2/n" (Summary of results)). "Optimally efficient rate when B and d_max are constants" (1/(pn), as in SUTVA).
- **Cluster-randomised** (T equal clusters, pT treated): Var = (1-p)/(p(T-1)) * (variance across clusters of cluster-mean influence L'_tau); bound B^2 (max_tau dbar_tau)^2 / (pT). Larger than CRD when d_max constant and clusters not of constant size; could help when d_max grows (balance influence across clusters; requires network knowledge).
- **Uniform saturation** (stratified within clusters): Var = (1-p)/(pn) sum_tau n_tau^2/(n(n_tau-1)) V_tau, V_tau = within-cluster variance of L; improves on CRD if clusters are homogeneous in influence (matched pairs when p=1/2). Varying saturation: Var = sum_tau (1-p_tau) n_tau^2 / (p_tau n^2 (n_tau - 1)) V_tau, but biased.
- Prerequisites: additivity (Y linear in z, no interactions among spillovers), neighbourhood interference not needed (dense gamma allowed), baseline estimate available and stable, static network and effects ("does not apply to dynamic settings"), equal marginals.
- Negative result: without baseline information no individually weighted linear estimator is unbiased unless components are treated jointly; "it is difficult for simple estimators to distinguish between the response due to baseline values {alpha_i} and that due to network effects {gamma_ji}" (Summary of results).
- The Yu estimator is in effect a SUTVA-free "scale-up" with no covariate adjustment; no analogue of a regression fit or of extrapolation to the corners. **[analyst note]** its variance 1/(pn) times Var(L_i) with Var(L_i) <= B^2 d_max^2 is the structural analogue of the d^2/(pn) variance scalings other analyses may produce, but for a different estimator and a different (additive, baseline-known) model.

### 3(d) Simulations / experiments
None in the main text. Motivating examples only (masks, LinkedIn, vaccine). SI Appendix may contain direct/interference effect results ("we show results for the direct treatment effect and the network interference effect in SI Appendix") and proofs: **[UNVERIFIED]**.

### 3(e) Limitations (stated)
Needs baseline estimates (average pre/post baseline equality violated by temporal trends, e.g. variant change); additive linear model (not saturation / threshold / binary outcomes); static network; unbiasedness requires equal marginal treatment probabilities; Insight 1: without prior information any unbiased estimate must use network structure; variance-reducing designs need network or covariate knowledge; extensions to nonlinear terms and to relaxing the baseline requirement are "being studied by C.L.Y. and coworkers (39, 40) in forthcoming papers" - not read.

---

## 4. What changes the positioning

Question: has any of the three papers already characterised bias/variance of regression-based GATE estimators at the corners (all-treated/all-control) as a function of degree, treatment probability p, design and interference form, or given a variance law, a closed-form bias, or a leverage diagnostic?

**Short answer.** None of the three does so for a *misspecified or generic* regression-based estimator as a function of degree / p / graph / interference form. Closest content, by paper:

1. **Chin (2019): variance law for the correctly specified linear regression estimator, expressed via extrapolation distance.** This is the nearest thing to a variance law / leverage diagnostic that exists in the three papers.
 - Theorem 1 (p.14): "Var(tau_hat) = sigma^2 (||omega_0||^2_{Gamma_0} + ||omega_1||^2_{Gamma_1})" with Gamma_w = E[(X_w'X_w)^-1].
 - Theorem 2 / eq. (19) (p.16): V = sigma^2 { 1/(pi(1-pi)) + ||omega_0 - mu_X||^2_{Sigma_X^-1}/(1-pi) + ||omega_1 - mu_X||^2_{Sigma_X^-1}/pi }: dependence on pi and on the Mahalanobis distance of the counterfactual (corner) feature mean from the observed mean. **Positioning consequence:** a claim of the form "variance of the OLS-GATE estimator is governed by the distance of the corner feature vector from the design mean (leverage), inflated by 1/p and 1/(1-p)" is *not* novel for correct specification with iid errors; it is in Chin's Theorem 2. What Chin does not do: connect it to degree, graph structure or interference form; treat misspecification; give any bias formula.
 - The paper explicitly leaves the degree/graph dependence open: "the quantities E[(X_0'X_0)^-1] and E[(X_1'X_1)^-1] may not be O(n^-1) in which case tau_hat would not converge at a sqrt(n) rate" (Sec. 3.4, p.15); "Understanding combinations of network structures and interference mechanisms that give rise to singular X_w is of interest to practitioners but outside the scope of our study here" (footnote 2, p.14); "It would also be useful to have a thorough understanding of the combinations of network structures and experimental designs that correspond to the mathematical assumptions (exogeneity, full-rank design) listed in this paper" (Discussion, p.29).
 - Empirically (Table 2, p.22) the adjusted estimator's true SE is ~1.15 versus ~0.073 for DM (n = 762, p = 0.5, features frac + num), even with no interference; Chin does not discuss this variance inflation or tie it to the corner (num1 corner at d_i). Table 3: SE 0.252 vs 0.077 (n = 11,586). And on p.24: "estimators appear to have more trouble handling the real-world network structure of the Caltech network, compared to the artificial small-world network" (no explanation).
 - Extrapolation is acknowledged only informally (Fig. 2 caption, p.5, quoted above).
 - **No bias result under misspecification**: only Prop. 1 (unbiased under Model 3).
2. **Han & Ugander (2023): empirical and informal remarks; consistency with unspecified dependence on degree/p.**
 - "In GATE estimation, we are always predicting for a data point that is outside the range of our observed/training data and hence a simple model can be quite reliable." (p.19) - recognises the extrapolation, asserts rather than analyses.
 - "for the truncated linear-in-means model, the true covariates are highly correlated, causing the oracle adjustment estimator to have a large variance" (p.20); Table 3: oracle RMSE 4.45 vs 2.47 for ReFeX-LASSO in Model 6 - an observed variance penalty from collinear correct features, not a law.
 - "Since this network is quite dense, estimation of the GATE would be very difficult when interference is strong." (p.16) - a qualitative statement about degree, no quantification.
 - Theorem 4.3 gives consistency with a Lasso l2 bound and RE assumption; no dependence on degree, p or the corner is derived beyond the toy Prop. 4.5 (disjoint cliques; kappa involves p(1-p) and 1/(M-1)). No bias closed form, no leverage diagnostic. Misspecification (nonlinear) only simulated (Table 5: biases of -1.56 to +1.33 for adjusted estimators).
 - Only p = 0.5 and one dense graph (plus Cai graph for coverage) are simulated; no sweeps over degree or p.
3. **Yu et al. (2022): a bias closed form and variance law, but for a different (baseline-corrected, network-free, non-regression) estimator under an additive model.**
 - Bias: "E[TTE_hat] - TTE = (1/n) sum_{(k,i) in E} (Cov[z_i,z_k]/Var[z_i] - 1) gamma_ki" (simple estimator, Sec. "Additivity is not sufficient") and "(1/n) sum_{(i,k) in E} (E z_i/E z_k - 1) gamma_ik" (baseline-corrected estimator).
 - Variance: CRD "Var = (1-p)/(p(n-1)) * population variance of L_i", bounded by "B^2 d_max^2/(pn)", with the consistency condition on d_max^2/n. Dependence on degree (d_max), p, and design (CRD / cluster / saturation) is explicitly characterised. This is the closest precedent for "variance law as a function of degree, p and design", but it concerns an estimator that has no fitted outcome model and is not evaluated at corners by extrapolation, so it does not cover regression-based GATE estimators. SI Appendix not read, so claims in the SI (e.g. CLT, direct-effect results) are unverified.
 - Theorem 1 is a bias impossibility result for a *simple* weighted linear class (not for fitted regressions).

**Checklist of the specific items asked about** (from the three papers only; nothing else was read):
- Bias closed form for regression-based GATE estimators under misspecified interference: **not present** (Chin has unbiasedness under correct specification only; Han-Ugander none; Yu has closed-form bias for its own estimators).
- Variance law for regression-based GATE estimators: **present only for correct-specification OLS** (Chin Thm 1, 2); **no explicit dependence on degree or graph**; dependence on pi through 1/pi and 1/(1-pi).
- Leverage / extrapolation diagnostic: **implicit** in Chin's ||omega - mu_X||_{Sigma^-1} term; not named, not computed in the experiments, not used as a diagnostic.
- Dependence on nonlinearity of interference: **simulations only** (Chin Sec. 5.5; Han-Ugander Table 5); no theory.
- Dependence on degree/density: **qualitative remarks only** for regression estimators (Han-Ugander p.16, p.21; Chin p.24); Yu's d_max^2/(pn) is for a different estimator.
- Dependence on design (clustered vs Bernoulli) for regression estimators: **not covered** (both regression papers are Bernoulli-only and flag it as future work; Yu covers designs for its own estimator).
- Dependence on p: Chin's eq. (19) only; Han-Ugander p = 0.5 only; Yu p enters as 1/p in the variance.

What these results do and do not constrain for our own positioning: the safe novelty claims are those that (i) address *misspecified* regression adjustment (nonlinear/ longer-range interference vs the fitted feature set), (ii) give the bias (not just variance) at the corners, (iii) quantify the dependence on degree, graph structure and p, (iv) cover designs beyond Bernoulli, and (v) provide a computable leverage-type diagnostic. A claim that "variance of corner predictions is controlled by the Mahalanobis distance of the corner feature vector and blows up as 1/p, 1/(1-p)" needs to be attributed to Chin (2019), Thm 2.

---

## 5. Rule compliance report

- Papers fetched directly: arxiv.org/pdf/1808.08683, arxiv.org/pdf/2302.04997, arxiv.org/abs/ pages for both (only to read version history), and the Yu et al. full text through the DOI-to-PMCID converter and the Europe PMC full-text XML endpoint. PNAS site, Europe PMC PDF render and the PMC SI link were attempted for the Yu paper (403 / proof-of-work page); no other sites.
- One literature-search query was run, using the exact title of the Yu et al. paper. It returned three records (title + short abstract snippet only): the Yu et al. paper itself, "Causal message-passing for experiments with unknown and general network interference" (PNAS 2024) and "Designs for estimating the treatment effect in networks with interference" (Annals of Statistics 2020). I read only the ~500-character snippets of the latter two, which concern design and message-passing, and did not open them. Neither title/snippet is about error/bias/variance of regression-based GATE estimators, to my reading; flagging for transparency.
- The Yu et al. XML contains a reference list with arXiv links (I did not open any); I converted and read only the article body, not the reference list. The three papers' own references to other works were not followed.
- Nothing else of the forbidden kind was encountered. All downloaded files are in `/hutian/reading/` (not under the repo); only `pdftotext` was run on the PDFs; the Yu XML was parsed by my own text-conversion script kept in `/hutian/scripts/`.

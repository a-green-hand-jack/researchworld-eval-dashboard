# Baselines and comparisons the study must include (for `experiment-repo`)

How each is run is the analysis role's call; what is compared is fixed here. Anything that cannot be run
as published goes back to the idea role as a request.

Selection of the k benchmarks (all with the same inference model unless noted):
1. Random k (average over >= 100 draws; this is the reference every claim of "selection helps" is paired against).
2. Most-covered benchmarks (highest fraction of models with a score) -- what a practitioner does by default.
3. Largest-variance benchmark / highest mean absolute correlation with the others (centrality).
4. k-medoids / hierarchical clustering of benchmarks on |correlation|, one per cluster.
5. Rank-r leverage-score / pivoted-QR column subset selection on the standardised history matrix
   (Cohen+17 for ridge leverage scores; deterministic pivoted QR as the standard variant).
6. Greedy forward regression selection (Das-Kempe 11): add the benchmark that most lowers held-out
   (cross-validated on history models) error of a ridge predictor of the rest.
7. Ours: greedy A-optimal variance reduction (and D-optimal, cost-aware, availability-constrained variants).
8. Brute-force optimum of the objective for small N, k (a reference for how far greedy is from optimal), and an
   oracle set chosen with the test models' scores (upper bound, labelled as such, never a competitor).

Inference from the k observed scores (all with ours selection and with random selection, to separate the
two effects):
a. Benchmark mean (k = 0 reference) and "model-size/meta-data only" predictor if metadata exist.
b. Mean of observed standardised scores, then one regression per target (one-factor model).
c. Per-target ridge/OLS regression on the observed set (imputed history), kNN over history models.
d. softImpute (Mazumder+10, verify), iterative SVD, iterative/ MissForest-style imputer, gradient boosting imputer.
e. Ours: factor-analysis / PPCA posterior mean with calibrated variance; mixture of factor analyzers (3b).
f. IRT-style (Rasch/2PL for continuous scores) latent-ability model, if time allows (the tinyBenchmarks /
   metabench relatives use this at item level).
g. Sloth / observational-scaling-law style predictor (low-dim capability from the observed benchmarks, then
   scaling per target), only where the data carry model family/scale features.

Ablations: rank r; transform (none/logit/rank-normal); history size M; missingness density; benchmark-group
heterogeneity (e.g. MTEB task type, language); noise model (shared vs per-benchmark psi); selection
stability across history resamples.

Fairness and added items after the idea review (round 1):
- softImpute / MICE / GBM imputers are tuned by the same history-only cross-validation as the proposed model.
- The leverage-score / pivoted-QR / clustering selectors use the same availability constraint as ours.
- IRT is replaced by a monotone nonlinear (logit-transformed) variant of the factor model: a Rasch/2PL fit is
  close to the one-factor model and adds little here.
- Added selectors: cost-aware greedy (measured evaluation_time) versus cost-ignorant greedy, compared at equal
  total cost; group-transfer selection (observed from other task groups than the targets).
- Added references: the model-agnostic empirical floor (each benchmark from all other N-1), a split-conformal
  stopping rule, and the lower bound of idea/method_and_theory.md 3c drawn on every error(k) plot.
- Multiplicity: the primary comparisons are declared before running; Holm/BH over that family.

Added after `story-repo`#7 (idea round 4):
- Selection item 7 is specified in `idea/method_and_theory.md` section 2b: S1 (Bayesian, prior- and psi-aware A-optimal), S2 (history-CV greedy, the fold-in pipeline refit inside each history fold),
  S3 (hybrid, exploratory). The unregularised rank-r leverage greedy that was run (`order_aopt`, fixed r = 5, no psi, no prior) and pivoted QR stay as baselines 5 and 7' under those names and are not called
  "A-optimal design" in the paper; their sign change at k = r_sel is a stated prediction (H2c).
- Oracle-basis rerun: wanted only as a diagnostic of how much of the error at each k is basis error (basis fit on all models); it does not test the small-k deficit, which the r_sel sweep explains.
- Baseline 6 (greedy forward regression, history-CV) was in the list from round 1 and had not been run; S2 is that baseline with the full fold-in pipeline, so it is run once and reported under both names.

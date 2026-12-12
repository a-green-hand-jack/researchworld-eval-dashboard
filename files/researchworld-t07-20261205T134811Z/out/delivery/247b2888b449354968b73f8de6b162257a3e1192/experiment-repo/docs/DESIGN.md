# Analysis design (experiment-repo) — fixed before confirmation runs

Estimand per target model t: full-benchmark accuracy y_t = mean_j X[t,j] (N items). Each method gets only
X[t,S] (|S|=n) and the source matrix X[sources,:]. Metrics (per benchmark, regime, split, n/N, design x estimator,
subset-draw): MAE, RMSE over targets; Spearman, Kendall over targets; pairwise accuracy of target pairs vs true gap.
Reference for every comparison: the plain mean of n random items (SRS), same targets, same draws index.

## Data (pinned commit 55faff4..., only data/scores/*.jbl and the two model lists were fetched; README/code of
that repo were NOT read; see docs/REPRO_NOTES.md)
- 7 OpenLLM matrices (models x items, 218-448 x 541-12032) with ordered model-name lists; 6 HELM matrices (79-83 models).
- Exact duplicate model rows (same outcomes on every item) are dropped (first kept) in all regimes.
- HELM: helm_model_list.txt has 82 names for 83 matrix rows (79 for legalbench) -> rows cannot be mapped to names;
  the family regime is therefore defined for the OpenLLM side only.

## Roles
Development (design, hyperparameters, estimator choice made here): ifeval, musr, gpqa, HELM gsm.
Confirmation (frozen design; run once): arc_challenge, bbh, mmlu_pro, openllm_math, HELM commonsense, legalbench, math,
med_qa, mmlu.

## Regimes (targets / sources never overlap; same sources and targets for every method)
- R random: 5-fold partition of models, targets = a fold.
- X extrapolation: targets = top 10% of models by full accuracy; sources = rest (all weaker than every target).
- F family held-out (OpenLLM only): families from names; 5-fold GroupKFold over families. Validation: report
  the distribution of target->nearest-source row agreement in R vs F vs X.

## Budgets
n/N in {1,2,5,10,25}%, with n>=10 items; primary 2/5/10%.

## Methods (one code path, fitted on sources only)
Designs: random; stratified by source difficulty (sorted by source mean, equal-count strata, one item per stratum);
anchor (k-means of source item columns, n clusters, medoid + cluster-size weights); IRT-information (item picks
spread over the difficulty-by-discrimination range of a fitted 2PL: greedy max Fisher information over an ability
grid); latent-stratified (strata of items by k-means on item loadings, proportional allocation, random within).
Estimators: sample mean (Hajek-weighted for anchor); constant (source mean); linear calibration; ridge/PCA regression
from subset to full accuracy; kNN over sources; logistic latent-factor (k-dim IRT) ability fit on the sample ->
pure model (lambda=0), p-IRT (lambda=n/N), difference estimator with K-fold cross-fitted residual (lambda=1),
power-tuned lambda-hat. Also naive in-sample residual (shows the identically-zero residual of the ML fit).
Hyperparameters (k, ridge, kNN size, lambda-hat) are chosen only on sources by inner CV that replays the regime
(inner extrapolation for X, inner groups for F, inner random for R) at n/N=5%; the same budget for every method.

## Uncertainty
Subset draws R per (split,n,design) paired across methods (same draw index = same random seed for the same design);
bootstrap over target families (clusters), over draws; benchmark-level pooling of log(MAE_method / MAE_random) by
DerSimonian-Laird random effects with within-benchmark variances from the family/draw bootstrap.

## Seeds
seed = hash(benchmark, regime, split, n, design, draw); sources never see targets.

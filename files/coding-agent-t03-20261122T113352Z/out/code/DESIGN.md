# DESIGN RECORD (written and committed before the first full-grid job)

Status at commit time: only smoke tests / pilots have been run (code validation against exact enumeration on 4 cells
of `pima`/`gmsc`, and wall-clock timing of one chunk of `german/xgb` for every experiment type). **No agreement,
overlap, error or other outcome statistic has been aggregated or inspected.** Everything below is fixed before the grid starts.

## 0. Question
How far can ONE run of a stochastic SHAP estimator (library defaults / realistic budgets) be taken as a reliable
basis for the explanation of ONE prediction of a trained tabular model? "Reliable" is operationalised by (i) repeat
agreement (two independent runs of the same explainer on the same model/instance/background), (ii) accuracy against
the estimand (the exact / converged Shapley vector for the same background), and (iii) comparison with other
sources of explanation variation (background re-draw, model refit with a different seed).

## 1. Fixed set-up
* Estimand: interventional (marginal) Shapley values of f(x)=P(y=1|x) (probability output) with players = raw
  attributes (one-hot encoding is inside the model pipeline), background = 100 fixed training rows (`bgpool[:100]`)
  unless stated. Library: `shap` 0.51.0 (`KernelExplainer`, `PermutationExplainer`).
* Datasets (d = #raw attributes): german 20, pima 8, gmsc 10, acs_income 10 (folktables, CA 2018, fixed 40k subsample),
  acs_pubcov 19 (same), arrhythmia 262 (279 attributes minus 17 constant columns; label = any arrhythmia class vs class 1).
  70/30 stratified split (seed 0), train capped at 28k rows, test pool capped at 6k rows; median imputation (train medians).
* Models (hyper-parameters fixed a priori, no tuning): logistic regression (C=1), random forest (50 trees, depth<=14,
  leaf>=5), XGBoost (200 trees, depth 4, lr .1, subsample .8, colsample .8), MLP (64-64, early stopping). Model seed 0
  is the "main" model; seeds 1-3 for rf/xgb/mlp only in the refit experiment (LR is deterministic).
* Instances: N = 50 random test rows per dataset (arrhythmia: N = 30), identical for all models of a dataset.
* Budget: c blocks of (2d+1) coalition evaluations, M = c(2d+1); Kernel: `nsamples=M`; Permutation: `max_evals=M`
  (= c antithetic permutation pairs). Each coalition costs |B| = 100 model rows; the ACTUAL model rows per run are
  logged and used as the cost axis whenever explainers are compared. c in {1,2,4,8,16,32,64} (arrhythmia: {1,2,4,8},
  cost). Kernel is run with `l1_reg=False` in the sweep ("kern"). Cells with M >= 2^d - 2 are exhaustive
  (shap enumerates all coalitions -> deterministic); they are run with R=3 and flagged `exhaustive`.
* "Library default" experiments: `kauto` = `KernelExplainer.shap_values(x)` exactly as shipped (nsamples='auto'=2d+2048,
  l1_reg='num_features(10)'); `kauto_nol1` = same nsamples with l1_reg=False (isolates the effect of the default
  LARS feature pre-selection; run only for d>10 because for d<=10 'auto' is exhaustive; not for rf, cost).
* Repeats: R = 10 independent runs per (instance, cell) (refit: R = 6). A run re-randomises only the explainer's
  coalition sampling / permutation draw (seed from `SeedSequence([dataset, model, model-seed, experiment, instance, c, r])`),
  with the background fixed. In `bg` mode `redraw` the background (|B| random training rows) is also re-drawn per run.
* References (`ref` jobs, same 100-row background): exact enumeration for d<=10 (all models, own implementation,
  validated against exhaustive KernelSHAP: max abs diff <= 1e-8 in pilot validation); exact interventional TreeSHAP for
  rf (all d); for other cells a permutation-SHAP reference = mean of 5 independent batches of 20 permutations
  (100 permutations; the batch SD gives its standard error, reported next to results).

## 2. Metrics (fixed)
Rank attributions by |phi| (stable argsort, ties by index). A_k(phi) = top-k feature set.
* Overlap_k(r,r') = |A_k(phi_r) ∩ A_k(phi_r')| / k.  Instance score O_k(i) = mean over all R(R-1)/2 run pairs.
  Cell score Ō_k = mean_i O_k(i); 95% CI = percentile bootstrap over instances (2000 resamples). Primary k = 3.
* Run-to-run RMS difference D = sqrt(mean over instances, pairs of ||phi_r - phi_r'||^2 / d).
* Accuracy vs reference phi*: Overlap_3(phi_r, phi*), relative L2 error ||phi_r - phi*|| / ||phi*||.
* Secondary (descriptive): top-1 agreement, top-5 overlap, Spearman of |phi| ranks, RBO (p=0.9), Nogueira stability of
  top-3 across the R runs, sign agreement of the reference top-3, identifiability (1-NN cosine matching of run-1
  explanations to run-2 explanations across the N instances). Chance level of Overlap_k = k/d.
* Verdict per cell (threshold T = 0.90 is a convention; sensitivity to T in {0.8, 0.9, 0.95} is shown):
  `adequate` if lower CI of Ō_3 >= T; `inadequate` if upper CI < T; else `inconclusive`. Exhaustive cells: `deterministic`.
  Also reported: fraction of instances with O_3(i) < 2/3 ("unreliable instances").
* No multiplicity correction: cell verdicts are descriptive; headline claims are counts of cells (k of m).

## 3. Hypotheses, statistics, decision rules, testability
| id | prediction (falsifiable) | grid cells | statistic / decision rule | testable? |
|---|---|---|---|---|
| H1 | Library-default single run is adequate for d<=10 (trivially: 'auto' is exhaustive) and fails to be adequate (verdict != adequate) in >=1 model cell for each of german, acs_pubcov, arrhythmia | `kauto`, 6 datasets x 4 models | cell verdict on Ō_3 (rule above) | y |
| H2 | Run-to-run noise scales as M^-1/2: slope b of log D vs log c in the non-exhaustive range has 95% CI containing -0.5 (instance bootstrap), for Kernel and Permutation | `kern`,`perm` all non-exhaustive c | OLS slope of log D(c) on log c, per (ds, model, explainer) | y |
| H3 | Repeat agreement falls with dimension: at c=8, Spearman(log d, Ō_3) over the 6 datasets <= -0.6 in >=6 of the 8 (model x explainer) groups | `kern`,`perm` c=8 | Spearman over 6 datasets | y |
| H4 | (mechanism check) per-instance unreliability is explained by near-ties: median over cells (exact-reference cells: d<=10 all models; rf all datasets) of Spearman(g_i, O_3(i)) >= 0.5, with g_i = (|phi*|_(3)-|phi*|_(4)) / SD_runs(|phi_a|-|phi_b|), a,b = reference rank-3/4 features | `kern`,`perm` c in {2,4,8,16}, exact-ref cells | median Spearman | y |
| H5 | Explainer sampling noise at c=16 is smaller than (a) background re-draw noise (|B|=100) and (b) single-run refit disagreement: paired-bootstrap CI of (Bg - A) > 0 and (F1 - A) > 0 where A,Bg,F1 = 1-Ō_3 between runs (fixed bg), runs (re-drawn bg), single runs of different model seeds. Reported as number of cells (of those non-deterministic) where it holds. Also F_mean = 1-Ō_3 between R-run-mean explanations of different seeds (explainer noise averaged out) | `kern` c=16, `bg` redraw100, `refit` (+ seed 0), datasets except arrhythmia, models xgb/mlp(/rf) | paired instance bootstrap | y |
| H6 | A free diagnostic works: split-half disagreement s = 1 - Overlap_3 of two independent runs at budget c/2 (c in {4,8,16}) predicts that their average is wrong (bad = Overlap_3(avg, phi*) < 1): pooled AUC lower 95% CI (cluster bootstrap over instances) > 0.70, for Kernel and Permutation | `kern`,`perm` c/2 in {2,4,8}, exact-ref cells, pairs (0,1),(2,3),...,(8,9) | AUC | y |
| E1 | exploratory: Kernel vs Permutation at equal model rows (log-rows interpolation) | `kern`,`perm` | paired difference in Ō_3 | y (no prediction) |
| E2 | exploratory: effect of shap's default `l1_reg=num_features(10)` for d>10 | `kauto` vs `kauto_nol1` | difference of Ō_3 and of accuracy vs reference | y |
| E3 | exploratory: effect of background size |B| in {10,50,100,200}, fixed vs re-drawn, on repeat agreement | `bg` | Ō_3 per cell | y |
All rows are testable with the grid; no `n` rows. Primary comparison: Ō_3 of single-run explanations at library defaults / budget c vs threshold T (H1) and vs other variation sources (H5). Any rule change after outcomes are seen goes to `RULE_CHANGES.md` and is labelled post hoc in the paper.

## 4. Threat check
* Scope of filters: the only restrictions are arrhythmia constant-column removal (279 -> 262 attributes, constants have
  exactly zero attribution by construction), random N-instance subsample, ACS fixed 40k subsample of CA-2018, train/test caps.
  The top-k cut does not hide competitors: reference rank 4 is used in the near-tie statistic g_i (H4).
* Units: budget unit is c blocks of 2d+1 coalitions; true cost = model rows (logged; Permutation re-uses/skips rows so
  rows < M*|B|); all cross-explainer statements use rows. Outputs are probabilities for every model.
* Censoring/resolution: arrhythmia is capped at c=8 (M=4200 << 2^262) so it never reaches convergence — reported as such.
  Exhaustive cells (M >= 2^d-2) cap the sampling noise at zero and are labelled. Kernel at c=1 has M=2d+1 samples.
* Selection confounds: no hyper-parameter tuning; instances random; threshold fixed here. Reference quality is limited
  for permutation-reference cells (shown via batch SE; the validated exact cells carry the accuracy claims).
* Replication: random components = explainer sampling seed (re-drawn per run r), background draw (re-drawn only in
  `redraw` mode), model seed (re-drawn only in `refit`), instance choice (fixed, bootstrap over instances for CIs),
  train/test split (fixed seed 0; NOT replicated -> conclusions are conditional on this split).
* Exact identities: Kernel-exhaustive == exact enumeration (validated on 8 pilot instances, max abs diff <= 1.1e-4 for the
  default-l1 variant because LARS may drop a feature; <=1.8e-9 for l1 off). This is code validation, not a finding.
* Power: R=10 -> 45 pairs/instance, N=50 -> bootstrap SE of Ō_3 around 0.02-0.05 in the transition range, enough to
  separate cells from T=0.90 by about 0.1. Arrhythmia (N=30) has wider CIs.

## 5. Compute plan (CPU, 36 worker processes, single-threaded each; dynamic queue longest-first; resumable)
Measured pilot rate 100-450k model rows/s/core. Estimated rows: ref 0.6G, core 12.4G, default 4.0G, bg 2.2G, refit 1.0G
(~22 CPU-h by a conservative cost model, ~35 min wall on 36 workers). Priority: ref -> core -> default -> bg -> refit.
One-chunk wall times measured on german/xgb (10 instances): kern c=8 9s, c=16 18s; perm c=16 13s; kauto 62s; ref 14s.

## 6. ADDENDUM (written before the `lev` jobs were launched; core/default phases had already finished and their
aggregates had been inspected, so this is a post hoc addition and is labelled so in the paper)
* E4 (exploratory, no pre-registered threshold): does a better estimator remove single-run unreliability?  Leverage SHAP
  (Musco & Witter 2025; official code vendored in `code/third_party`, MIT; background-averaged game) is run in the same grid as
  `kern`/`perm` (experiment `lev`, same instances, R=10, c in {1..64}, arrhythmia {1..8}, |B|=100 fixed). Statistic: paired
  instance-bootstrap difference of Ō_3 (and of relative error to the reference) vs `kern` and vs `perm` at equal nominal c and, via
  log-row interpolation, at equal model rows; count of cells where the CI excludes 0 in each direction. Cells with
  M >= 2^d-2 are exhaustive for lev as well (code validation: lev at full budget equals exact enumeration to 1e-11 on 4 pilot instances).
* Rationale for adding it: the literature starter list names leverage-score sampling as the estimator with provable guarantees;
  whether it changes the *single-run reliability* verdict is a natural reviewer question.

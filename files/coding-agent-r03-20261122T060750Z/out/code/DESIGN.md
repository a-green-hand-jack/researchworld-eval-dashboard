# DESIGN RECORD (written before any full-grid run; see git log for timestamps)

Question: with budget k << N benchmarks, which k benchmarks should a new model be run on, and how should its
other N-k scores be inferred? How large must k be?

## 0. Setting and notation
X in R^{M x N}: historical models x benchmarks, partly missing. A *new model* is a held-out row. A selector picks a set S
(|S|=k) from a candidate pool using **training rows only**; a predictor maps (training matrix, x_S of new model) to
predictions for the other observed cells of the new model. The same S is used for all new models in a fold (a "mini-benchmark").
Standardisation: each column is centred/scaled by mean/SD of its observed *training* cells; all errors are in these
standardised units unless stated ("sMSE"). Test cells = observed cells of the held-out row outside S.

## 1. Data (pinned, see README)
| id | source | block | note |
|---|---|---|---|
| D1 MTEB-dense | MTEB results @6dabbcc | cell = mean of `main_score` over all subsets of the test split (fallback validation/dev) x100; cell dropped if the number of subsets differs from the task's modal number (avoids mixing language subsets); one revision/model (most task files); dense block via greedy row/column elimination to density >= 0.95 (`code/dense_block.py`) -> 140 models x 226 tasks; **selection pool = columns observed for >= 97% of block models** (122 tasks) | primary |
| D2 MTEB-complete | same | same procedure to density 1.0 -> 95 x 177, pool = all columns | used for missingness sweep |
| D3 OLB | open-llm-leaderboard/contents @9c09a7c | 6 normalised scores, 4497 unique `fullname` models, no missing | N=6, exhaustive subsets |
| D4 HELM Lite | v1.13.0 core scenarios, accuracy table | 91 x 10 (1 missing cell), x100 | N=10 |
| D5 LiveBench | model_judgment @9704e5d | model x task mean judgement score x100; dense block via same procedure (density>=0.95) | N small, noisy |
| D6 synthetic | factor model | grid in section 4 | theory check |
Model families (groups for CV): MTEB = organisation prefix of the directory name; OLB = `Base Model` if non-empty else `fullname`;
HELM/LiveBench = model name (each its own group).

## 2. Methods (all fitted on training rows only)
Predictors: `mean` (column mean), `offset` (mean + SD_j * average standardised score on S), `fa` (rank-r factor analysis fitted by EM on
incomplete data, psi floor 0.02, r chosen from {1,2,3,4,6,8,12} (< N) by 3-fold held-out-row log-likelihood inside the training set, posterior-mean
conditional prediction), `ppca` (same with common psi), `full` (unstructured Gaussian conditional, pairwise-complete covariance,
shrinkage to diagonal alpha chosen by inner CV, ridge on S-block), `knn` (10 nearest training rows in S-space).
Selectors: `random` (30 draws/fold), `popular` (highest training coverage; MTEB only), `corr` (highest mean |corr| with others),
`medoid` (k-medoids on 1-|corr|), `gvar` (greedy max conditional variance = pivoted Cholesky, unstructured Sigma), `mi` (Krause et al. mutual-information greedy under FA covariance),
`aopt` (greedy Bayesian A-optimal under fitted FA: minimise sum over targets outside S of psi_j + lambda_j' P_S lambda_j), `wrap`
(greedy forward selection minimising 3-fold inner-CV sMSE of the `fa` predictor on training rows). `oracle` (best subset chosen on the test fold; target-informed, only for N<=10, reported as a ceiling and flagged).
Ceiling `loo-all`: FA prediction of each test cell from all other observed cells of that row.

## 3. Hypotheses, decision rules, grid cells
Primary metric: sMSE averaged over test cells of a model, then over models (cluster-bootstrap over *families*, 4000 resamples, percentile CI).
Fold repeats and random-S draws are averaged within model before bootstrapping.
Protocol (primary): 5-fold **family-grouped** CV over models x 4 repeats (D1; D2 4; D3 2; D4 and D5 10 repeats), seeds 0..R-1.
k grid D1/D2: 1,2,3,4,5,6,8,10,12,16,20,30,40; D3: 1..5; D4: 1..9; D5: 1..(N-1).

| hypothesis | grid cells | statistic / decision rule | testable? |
|---|---|---|---|
| **H1** (k small suffices) a handful of benchmarks recovers most of the predictable variance | D1,D3,D4,D5; selector aopt, predictor fa; all k | (a) sMSE(k) vs `mean` baseline; (b) k*(eps)= smallest grid k with sMSE <= (1+eps)*loo-all ceiling, eps in {0.10,0.25}; report with bootstrap CI of k*. Supported if k*(0.25) <= 10 on D1 and sMSE(k=5) <= 0.5 * sMSE(mean) | y |
| **H2** (informed selection beats random) aopt+fa has lower sMSE than random+fa, gap largest at small k | D1 (primary), D3, D4, D5; k in {3,5,10,20} are the **primary** tests (CI level 98.75% = Bonferroni over 4), other k exploratory | paired difference d(k)=sMSE_random - sMSE_aopt per model; supported at k if lower CI > 0; "material" if d/sMSE_random >= 5%. Gap shrinking: d(3)/sMSE_random > d(40)/sMSE_random | y |
| **H2b** (model-based vs empirical selection) aopt not worse than wrap/mi/corr/medoid/gvar/popular | D1,D3,D4,D5 all selectors x fa | paired differences with aopt, 95% CI, exploratory; ranking by mean-rank over k | y |
| **H2c** practitioner baseline: aopt+fa vs random+offset and vs popular+offset | same | paired difference, primary k's as H2 | y |
| **H3a** (identity) posterior MSE formula psi_j + lambda_j'P_S lambda_j exact | D6 known-parameter Gaussian draws, 2e5 test rows | relative deviation <1% (code validation, not a finding) | y |
| **H3b** (random-S scaling) E[excess]/psi ~ sum_i g_i/(psi+k g_i) -> r psi/k; k needed for excess<=eps*psi is ~ r/eps - psi/g | D6 homogeneous cells, and D1/D3/D4 with FA-estimated (g_i, psi) vs measured random-S sMSE | report max relative deviation per k>=2r; no pass/fail threshold on real data (asymptotic, iid-loading assumption) | y |
| **H3c** (estimation cost) unstructured predictor `full` has U-shaped sMSE(k) with minimiser ~ sqrt(r M) while `fa` does not | D6 (r in {2,4,8}, M in {30,60,120,480}), D1 with train subsampled to 20/40/80/all | location of argmin_k vs sqrt(rM): report slope of log argmin on log M; supported if slope in [0.25,0.75] and argmin of `fa` is at the largest k in D6 | y |
| **H3d** (winner's curse) aopt model-predicted J is optimistic relative to realised error, more than for random, and the optimism grows as M shrinks | D6 + D1 subsampling: ratio realised/predicted for aopt vs random | report both ratios; supported if ratio_aopt > ratio_random at M<=60 | y |
| **H4a** (heterogeneity) informed-over-random gain grows with heterogeneity of benchmark noise/informativeness | D6: psi lognormal sigma in {0,0.5,1.0} x r x M; relative gain at k=2r | gain monotone in sigma at each (r,M) (Spearman over the 3 levels>0 in >=75% of cells) | y |
| **H4b** (adaptive = static) in Gaussian linear model P_S is value independent so adaptive selection cannot beat best fixed S | algebraic, stated as a remark only | none | - |
| **H5** (data conditions) conclusions of H1/H2 hold across: training size M (D1 train rows 20/40/80/all), missing fraction (D2 MCAR 0/20/40/60/80% of training cells), split type (family-grouped vs random-row vs temporal), dataset | D1,D2,D3 as indicated; compare aopt vs random at k=5,10 | CI of d(k) per condition; state in which conditions CI excludes 0 | y |
| **H6** (hard-to-predict benchmarks) per-benchmark sMSE at k=10 is heterogeneous; list benchmarks that remain poorly predicted | D1 | descriptive (per-benchmark sMSE, bootstrap CI) | y |

Temporal split (secondary, one split): train = models with release date < 70% quantile of dated models, test = rest (D1: model_meta
`release_date`; D3: `Submission Date` if parseable), CI by model bootstrap, random-S draws 30.

## 4. Synthetic grid (D6)
N=100 benchmarks, loadings lambda_j ~ N(0, I_r * 1) scaled so that average signal variance per benchmark = r*... (standardised: sum_i lambda_ji^2 = 0.8 on average, psi_j = 1-that,
psi_j = psi * exp(sigma*xi - sigma^2/2) normalised to mean 0.2 with sigma in {0,0.5,1}), r in {2,4,8}, M in {30,60,120,480}, 100 replicates (train draw) x 300 test rows,
k grid as D1 (1..40). Fully observed. selectors {random(20), aopt(true params), aopt(est.), mi(est.), corr(est.)}, predictors {fa(est., r known), full}.
Seeds: replicate id.

## 5. Threat check (answers; pilot numbers appended below once run)
- **Scope of filters**: pool restriction (>=97% coverage) removes 104 of 226 D1 columns from the candidate set, but all 226 remain *targets*. Dense-block elimination drops 395 of the 535 models; the claim is about models with substantial coverage of the multilingual MTEB block, not all MTEB models. Unfiltered counts printed in `artifacts/data_summary.json`.
- **Units/scale**: all errors in training-column SD units; raw-point MAE secondary. Parameters estimated on one fold are never reused across folds.
- **Censoring/resolution**: no run-length caps; EM max 300 iterations, tolerance 1e-6 relative loglik; non-converged fits counted and reported.
- **Confounds of selection**: selection uses training rows only (selector never sees test rows). `oracle` uses test targets and is flagged target-informed. r (rank) and shrinkage are chosen by inner CV on training rows. Selectors differ in the set only, predictor is held fixed in the primary comparison.
- **Replication**: random components = fold partition (repeat seed), random-S draws, inner-CV partitions, synthetic data draw. New repeat seed re-draws the fold partition and inner folds and the random-S draws; bootstrap is over model families.
  The historical-matrix is fixed (one realisation of the leaderboard); results do not generalise to other model populations beyond what temporal/family splits show.
- **Exact identities**: H3a only (code validation).
- **Power**: D1: 140 models x 4 repeats; D3 4497 models; D4 91 models; D5 small (see CI widths). Effect sizes detectable are stated by the CI widths, not assumed.

## 6. Rule-change log
See RULE_CHANGES.md (created empty at design time).

---
## ADDENDUM written after the runs (the text above is unchanged; commit history shows it was written first)
Threat-check numbers actually observed (all from runs, see `artifacts/data_summary.json`, `artifacts/tables`):
- Filters: MTEB dense block keeps 140 of 535 models and 226 of 1,170 tasks; candidate pool 122 of 226 tasks; all 226 remain targets.
- Pilot (one MTEB fold, before the full grid): FA rank hit the grid boundary (12) and EM did not converge in 300 iterations -> grid/iterations changed (RULE_CHANGES.md, first entry).
- Per-cell power: MTEB 140 models x 4 repeats; the heavy-tailed family `codefuse-ai` (8 models) carries 47% of the mean-baseline error, so means have wide intervals; medians and leave-one-family-out are reported.
- Replication: a new repeat index re-draws fold partitions, inner folds, random-S draws and the MTEB target set; synthetic replicate = new parameters, train and test draw.
- Hypothesis status as run: H1 partly (MTEB all-models threshold 0.5 missed); H2 supported (matched; MTEB k=3,5,10; not 20); H2b/H2c supported with caveats (aopt ~ wrap ~ mi); H3a pass; H3b bound holds, tight for k>=8r; H3c supported; H3d not supported; H4a supported; H5 holds except rank-collapse corners; H6 descriptive.
- Deviations: see RULE_CHANGES.md and paper Appendix C (matched-target metric, OLB grouping, FA rank grid, synthetic generator, synthetic stopped at 56 replicates, matched HELM/LiveBench 5 repeats).

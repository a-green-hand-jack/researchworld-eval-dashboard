# Pre-registration of the analysis (frozen before the main runs)

Role `experiment-repo` (analysis). Thresholds are copied from the `Brief` (idea-repo wiki, rev. 2) §4–6 and the
`Outline` (story-repo wiki); every later change is appended under "Changes" with date and reason.
Frozen: 2026-12-06, before any main-grid run. What was seen before freezing: the *pilot* (below) and the
library-source reading that fixed the explainer definitions.

## 0. What the pilot (German Credit, first 16 prepared instances, R=20) showed, and what it changed
Pilot files are not part of the results (`/pilot` runs, not delivered). Pilot findings that changed the plan:
1. `shap` 0.51 `KernelExplainer` (a) already **pairs** every sampled coalition with its complement and enumerates the
   low-/high-size strata first, so "library default" and "paired" are the same sampler; (b) its default
   `l1_reg="num_features(10)"` **always** runs a LARS feature selection (keeps ≤10 attributes, sets the others'
   attribution to ~0), so for d>10 the library default is a *sparse, biased* approximation of the Shapley value, even
   for an additive model. We therefore report two library configurations: **`shap_default`** (as shipped) and
   **`shap_l1off`** (`l1_reg=False`: the same sampler without the selection), plus our own `kernel_paired`
   (Tier 2; paired, unit-weight constrained LS; used for H4) and `kernel_iid` / `permutation` (Tier 2).
2. At attribute level the library default `nsamples=2d+2048` is ≥ 2^d−2 for d=8 and d=10, so at the default the
   library **enumerates all coalitions** (exact given the background); the default is stochastic only for German
   (d=20). The budget grid therefore extends below the default; the default is the last grid point for d∈{8,10}.
3. In the pilot `shap_l1off` was ≥ 99% adequate at every budget (32 not yet tested), `shap_default` was not (it is
   limited by the selection step). The original grid up to 4096 coalitions was dropped (cost, no information); a
   lower end (32 for d=20) was added.

## 1. Design
- **Datasets** (attribute level, d players = original attributes): German Credit d=20, Pima d=8, GMSC d=10 (OpenML
  46929, median imputation), ACS Income folktables (MI, 2018, 1-Year) d=10. Split 70/30 stratified (seed 0); training
  set capped at 20 000 rows; held-out rows are the instance pool.
- **Models** (fixed hyper-parameters, no tuning; test AUC reported): LR (L2, C=1), RF (100 trees, min leaf 3; ACS 5),
  XGB (150 trees, depth 3, lr 0.1, margin), MLP (64-64, ReLU). Explainer-native scale: log-odds for LR/XGB/MLP, probability for RF;
  the other scale is an ablation.
- **Instances**: up to 100 random held-out + up to 100 held-out with predicted probability in [0.3, 0.7] per
  (dataset, model) (fewer if the pool has fewer; reported). Reason: precision target — instance-bootstrap CI
  half-width ≤ 0.03 on mean top-1 agreement; pilot SD of per-instance top-1 agreement at the default was ≈ 0.25
  (`shap_default`), so n≈200 is needed for the worst case. Claims cover only this population.
- **Budget** B = rows passed to `predict`, instrumented (`models.Counted`), per explanation:
  B = (m+1)·K + 1 with m coalitions (K=100). Grids in m — d=8: 8,16,32,64,128,254(default=exact);
  d=10: 16,…,512,1022(default=exact); d=20: 32,64,…,1024,2088(default). Wall-clock at the default is also recorded.
- **Repeats** R=20 per (instance, budget). **Protocol F**: fixed background (K=100, one draw per dataset), runs differ
  only in explainer seed; target = exact Shapley value for that background. **Protocol R**: each run draws its own
  K=100 background from the training set; target = Shapley value with a K_ref=min(1000, n_train) background; run on the
  first 100 instances at 3 budgets (d=8: 16,64,254; d=10: 32,128,1022; d=20: 128,512,2088).
- **References**: d≤10: full enumeration (every model; LR closed form and TreeSHAP cross-checked against it);
  d=20: LR closed form, interventional TreeSHAP (RF, XGB; accepted only if additivity error < 1e-5, else enumeration),
  MLP: antithetic permutation sampling with 2^15 coalitions, "converged, not exact", with (i) exact enumeration on a
  subset and (ii) an independent re-run as validation (reported). K_ref=300 for German-MLP protocol R.
  (shap's TreeExplainer silently keeps 100 background rows; larger backgrounds are chunked and averaged.)
- **Explainers**: Tier 1: `shap_default`, `shap_l1off`. Tier 2: `kernel_paired`, `kernel_iid`, `permutation`
  (own implementations, same budget accounting), on German and GMSC.

## 2. Primary criterion and verdicts (Brief §4)
- Run metrics against the reference φ*: **Cap_3** = Σ_{top-3(φ̂)}|φ*_i| / Σ_{top-3(φ*)}|φ*_i|; **material sign error** =
  sign flip on any attribute with |φ*_i| ≥ 10% of ‖φ*‖₁. Reported beside: top-1 agreement, top-3 overlap, RBO(p=0.9),
  cosine, relative L2 (full and after removing the leading attribute), Cap_1, Cap_5; nulls: random ranking and global
  mean-|φ| ranking.
- **Instance adequate at B**: P(Cap_3 ≥ 0.95 and no material sign error) ≥ 0.90, estimated over R=20 runs.
- **Cell** = dataset × model × explainer × protocol × B. Verdict by the fraction of adequate instances f:
  **sufficient** f ≥ 0.90; **unreliable** f < 0.50; **depends** otherwise. A verdict whose instance-bootstrap 95% CI
  crosses a threshold is marked *uncertain*. A "depends" verdict is reported with the separating conditions (C3) and
  a variance attribution, otherwise it is labelled *descriptive only*.
- **Anchored criterion**: explainer-noise loss (1−Cap_3 of a run vs φ*, mean over R) ≤ retrain-seed loss (1−Cap_3 between φ* of
  two retrains at equal accuracy |ΔAUC| ≤ 0.01, both orders averaged), per instance.
- **Budget-to-reliability**: smallest grid B at which f ≥ 0.50 / 0.90 / 0.99; right-censored if not reached.
- Robustness: Cap threshold {0.90,0.95,0.99}, k∈{1,3,5}, adequacy fraction {0.5,0.9,0.99}, metric (Cap_3 / top-3 overlap / RBO),
  scale (log-odds / probability). A verdict is *robust* if unchanged across the first three families.

## 3. Hypotheses (numeric, direction open; reported whichever way)
Primary explainer for H1/H2/H5 is **`shap_default`** (what is run in practice) with **`shap_l1off`** reported alongside.
- **H1** At the default budget (protocol F), for tree ensembles (RF, XGB) and MLP, the global ranking (top-3 set of mean-|φ̂| over
  the instance pool) is identical across two independent runs in ≥ 95% of disjoint run pairs, **while** the verdict at the default is
  not *sufficient* in at least half of the non-additive (RF, XGB, MLP) cells.
- **H2** Mean (1−Cap_3) falls with log-log slope in [−0.6, −0.4] over the grid points below full enumeration; the B for
  adequate-90% instances spans ≥ 10× between the 10th and 90th percentile instance (censored quantiles) in at least half of
  the non-additive cells.
- **H3** AUROC of margin/SE for "instance inadequate" exceeds that of each of {1−|p−0.5|·2 confidence, d, model class} by ≥ 0.05.
  margin = |φ*|_(3) − |φ*|_(4) (top-3 boundary gap); SE = pooled per-attribute SD over the R runs of the top-4 attributes.
- **H4** `kernel_paired` on LR: ≥ 99% of instances adequate at the smallest budget; GBM/RF the lowest adequate fractions among models.
- **H5** At the default budget, explainer noise ≤ seed floor for ≥ 75% of instances in more than half of the cells, but not in the 10% of
  instances with the largest noise loss (share noise≤floor < 75% there).
Pre-written headlines per Outline §4 apply.

## 4. Statistics
Unit = instance. Within an instance, average over R runs; pairs for reproducibility metrics are disjoint pairs (r, r+1 for even r).
CIs: percentile bootstrap (2000 resamples) over instances, per cell; pooled statements (several cells) use a clustered bootstrap (resample
cells' datasets then instances). No significance tests are used to select results; differences are given with CIs.
Retrain seeds: 20 candidate seeds (learner seed + random 90% training subsample), kept if |ΔAUC| ≤ 0.01 to the primary model on the test
split (target ≥ 10 kept); exact/converged φ* per seed with the same background; 100 instances (German MLP: 40).

## 5. Priorities / what may not be run
As Outline §5. A cell that is not run is marked *not run*. Tier 3 (Leverage-SHAP, ResNet/FT-Transformer) is dropped unless time remains.

## Changes

All entries below are dated. Status when they were written (2026-12-06): the main-grid jobs of §1 (R=20 for every instance, Tier-1
explainers, protocol F on all prepared instances and protocol R on the first 100) were already submitted and none had produced
output that anyone had read; only the stage-0 logs (model AUC, instance counts, additivity checks) had been seen. Every change
below was fixed before any repeat-run result was looked at; the frozen text above is not edited.

### 2026-12-06 (a) Verdict rule, strata, borderline (answer to `experiment-repo`#4 E2, E5; Brief rev. 3/5 §4)
- The point rule of §2 and its "uncertain" flag are **replaced** by the CI rule. CI = 95% percentile bootstrap (2000 draws) of the
  adequate fraction f, instances resampled within the random-held-out and boundary strata (stratum sizes kept); pooled statements
  across cells resample dataset×model clusters, then instances. **sufficient**: lower bound ≥ 0.90; **unreliable**: upper bound < 0.50;
  **depends**: the whole CI inside (0.50, 0.90); otherwise **borderline** (the CI straddles 0.90 or 0.50). Borderline is never rounded.
- Verdicts are given for the pooled instances and separately for the random stratum and the boundary stratum (p∈[0.3,0.7]).
- Instance extension: a borderline cell may get extra held-out instances in one round, doubling the instance count where the pool allows.
  Caps: German 300-row pool (100 random + all boundary rows found, 155–200 used) and Pima (231-row pool, 135–148 used): extension
  up to pool exhaustion only; GMSC and ACS (large pools): a full doubling; Arrhythmia (136-row pool):
  none. Status: **not yet implemented**; until it runs, borderline cells are reported as borderline. If it is not run, the paper says so.
- "Exact by construction" flag: the library default enumerates all coalitions when 2d+2048 ≥ 2^d−2, i.e. d ≤ 11 (checked in
  `shap` 0.51: for d ≤ 10 the selection step keeps all attributes, so the default equals the exact value for the background). The
  default-budget row of such a cell is flagged `exact_by_construction`; verdicts there are not evidence about sampling reliability.

### 2026-12-06 (b) Repeats and sizing (E3)
- Departure from Brief rev. 3: **R = 20 for every instance** (not R=10 extended to 20). Reason: the grids at d ≤ 10 are affordable
  at R=20 and the stored runs allow the sequential rule to be emulated exactly. Instance adequacy at R=20 is "≤ 2 failed runs of 20"
  (P ≥ 0.90; resolution 0.05); the emulated rule (first 10 runs, "≤ 1 failed of 10", extended to 20 within 0.15 of the 0.90 line) is
  reported as a diagnostic: the share of instance×budget decisions it would change (`grid_manifest.csv`).
- Sizing is on the CI of f, not on top-1 agreement: the instance counts of §1 (≤100 random + ≤100 boundary) are unchanged; the
  achieved CI half-widths are reported per cell (at most ±0.07 for f near 0.9 with 200 instances; wider where the pool is smaller).

### 2026-12-06 (c) Nulls, equal-cost alternatives, common budget (E4, E5; story-repo#4 asks 2)
- **Global-ranking null**: the mean-|φ*| ranking over the instances of the cell, used as the "run" of every instance, passed
  through Cap_3 ≥ 0.95. A ranking carries no signs, so the null can only meet the cap part; the like-for-like figure for the run is
  `frac_caponly` (Cap_3-only adequacy, same P ≥ 0.90). The null uses φ* of the very instances it is judged on (in-sample: generous to
  the null). **Random-ranking null**: Cap_3 ≥ 0.95 of random rankings, probability over 400 draws per instance. Reading rule: a
  "sufficient" cell whose global-ranking null is also adequate is read as "the local run adds nothing beyond global importance".
- **Equal-cost alternatives** from the stored runs: mean of 2 disjoint runs at B/2 (`eqcost2_*`, 10 averages per instance) and of 4 at
  B/4 (`eqcost4_*`, 5 averages: "adequate" then means all 5 adequate), available where B/2 (B/4) is a grid point; rows =
  j·rows(B/j) are stored. Adequacy by the same criterion against φ* and, for `shap_default`, against φ_lim.
- **Common budget** for cross-dataset verdicts: m = 128 coalitions (B = 12 901 rows, K=100), a grid point of every dataset except
  Arrhythmia (m = 256, B = 25 701, stated where used).
- Worst-10% tail: mean instance adequacy probability of the 10% least adequate instances (`tail10_mean_p`).

### 2026-12-06 (d) H1 and H5 denominators (E1; Brief rev. 5 R1)
- H1 and H5 count only cells where the default is stochastic (d > 11): German attribute level (RF, XGB, MLP), German one-hot column level
  (RF, XGB), Arrhythmia (XGB), for `shap_default` (with `shap_l1off` beside); protocol F. H1 clause 2 "the instance-level criterion fails for the
  worst 10%" is operationalised as: the verdict is not *sufficient* (lower CI bound < 0.90). Clause 1 is the share of disjoint run
  pairs (r, r+1; 10 per cell) with the same global top-3 set (`h1_global_top3_same_pair_share`). If the denominator is under 4 cells the result
  is called descriptive.

### 2026-12-06 (e) Column level, Arrhythmia, d (E7, E8a; idea-repo#6 request; story-repo#4 ask 1)
- Tier 1 (rev. 4): **German one-hot** (d = 61 players: one-hot columns and numeric attributes; LR, RF, XGB) and **Arrhythmia** (UCI, 452 rows,
  d = 261 columns after dropping constant and >50%-missing columns; binary target normal vs any arrhythmia; 70/30 stratified split, so 136
  held-out rows; LR and XGB; closed form / TreeSHAP references), both library configurations, protocol F only (protocol R is not
  run at column level). Grids in coalitions: d=61 {64,…,1024, 2170}, d=261 {256, 512, 1024, 2570}; the last is the library default.
  The Arrhythmia instance set is the held-out rows (100 random, then boundary rows among the rest, at most 36): wide CIs, borderline cells
  stay borderline. Cap_3 is primary; Cap_10 is reported beside it (`frac_k10`). Material-sign-error rule at d = 261: unchanged (|φ*_i| ≥ 10% of
  ‖φ*‖₁); the number of material attributes is stored per instance (`n_material`), and where it is 0 the sign condition is vacuous.
  One-hot columns evaluate off-manifold rows under the marginal value function (scope condition).
- ACS ungrouped is **not run** (its high-cardinality categoricals give thousands of players). d is therefore separable from dataset only
  inside German (d=20 vs 61) and between German and Arrhythmia; a controlled d sweep (German attributes merged into d'=12, 16 players) is
  Tier 2 and run only if compute remains. The paper states that d is confounded with dataset otherwise.
- Not run, said here so that "not run" is a plan, not an omission: the log-odds ↔ probability scale ablation (it needs φ* recomputed on
  the other scale), Tier-3 explainers.

### 2026-12-06 (f) C6: φ_lim and the decomposition (story-repo#4 ask 1; Brief rev. 5 R2)
- φ_lim = mean of 3 independent `shap_default` runs at 8× the library-default number of coalitions (d=20: 16 704; d=61: 17 360; d=261: 20 560),
  protocol F, on the first 100 prepared instances (60 for German MLP; strata interleaved), German, German one-hot, Arrhythmia. For d ≤ 10 the default is
  exact, φ_lim = φ*, and no φ_lim run is made. Each `shap_default` cell with φ_lim carries (a) verdict against φ* (all instances), (b) verdict
  against φ_lim on the φ_lim subset (`lim_*`), (c) Cap_3 / rel-L2 / adequacy of φ_lim against φ* (`lim_vs_star_*`). The residual noise of φ_lim (run-to-run spread of the 3
  runs at 8×) is reported.
- Estimands per cell and budget (relative to ‖φ*‖₂, mean over instances): noise = rms of runs around their repeat mean (`c6_noise_rel`);
  bias = ‖repeat-mean − φ*‖ debiased by noise²/R (`c6_bias_rel`); total = rel-L2 of single runs (`c6_total_rel`);
  background = excess of protocol-R single-run error over protocol-F error at the same B, and the shift of the target ‖φ*_R − φ*_F‖/‖φ*_F‖
  (`decomposition.csv`).

### 2026-12-06 (g) Secondary criterion and robustness family (Brief rev. 5 R3)
- Explanation-level criterion: instance adequate if rel-L2(φ̂, φ*) ≤ 0.10 in ≥ 90% of runs (`frac_l2`, `verdict_l2`, same CI rule); "sufficient for
  ranking" is never reported as "sufficient for the explanation" unless both are sufficient.
- Ablations recomputed from the same runs, each with its verdict: Cap_3 threshold {0.90, 0.99}; k ∈ {1, 5} (and 10 at column level);
  instance probability {0.50, 0.99}; Cap-only (no sign condition); metric ablation: identical top-3 set and RBO(p=0.9) ≥ 0.90. A verdict is
  **robust** if it is unchanged across the cap, k and probability families (`robust`); the metric ablation is reported beside.
- Budget-to-reliability uses the point estimate of f (smallest grid B with f ≥ 0.5/0.9/0.99), right-censored at the grid maximum.

### 2026-12-06 (h) H3 and the observable margin/SE (E6; story-repo#4 ask 3)
- **Oracle** version (mechanism): margin = |φ*|_(3) − |φ*|_(4); SE = pooled SD over the R runs of the top-4 attributes of φ* at that B.
  Outcome: instance inadequate at B (P < 0.90). **Observable** version (usable by someone holding one explanation): a *split-half run* = the
  mean of two independent runs at B/2 (equal cost); margin = gap of its own |φ̂|; SE_i = |a_i − b_i|/2 from the two halves, pooled over the top-4
  attributes of φ̂; outcome: adequacy of that split-half run against φ*. Available at grid points with B/2 on the grid. The Covert–Lee SE is not
  computed for the library estimator (it is for the unbiased estimator, Tier 2, not run).
- H3 compares AUROC of margin/SE with that of confidence |2p−1|, d, and model class (in-sample rate), pooled over cells below the default
  (exact-by-construction cells excluded), with CIs from resampling instances within cells, and within cell×budget groups. Variance attribution:
  McFadden R² of a logistic model for "instance inadequate" with factors {log B, model class, dataset (and d), explainer, margin/SE, confidence},
  alone and drop-one.

### 2026-12-06 (i) Smaller points (E8)
- Retrain-seed floor: reported with the number of equal-accuracy seeds kept per model; a model with fewer than 2 kept is reported with
  "floor not estimable".
- Every cell not run is a row `not run` in `grid_manifest.csv`.
- The pilot's figures stay out of every delivered table (Brief rev. 5 R5).

### 2026-12-06 (j) H4 reworded to what ran (`experiment-repo`#5; Brief rev. 7)
- The frozen H4 of §3 names `kernel_paired` (Tier 2). It did not run (not in the grid manifest). H4 is replaced by the Brief rev. 7 wording: **LR with
  `shap_l1off`** (the library's paired sampler with the feature selection off), in cells where the default is stochastic (d > 11: German attribute
  level, German one-hot, Arrhythmia): ≥ 99% of instances adequate (verdict by the CI rule of (a): lower bound ≥ 0.99 is read as "met", otherwise the
  point value and CI are reported) at the **smallest grid budget**; RF/XGB (and MLP at attribute level) to show the lowest adequate fractions. Not
  tested where the library enumerates all coalitions (d ≤ 11). No `kernel_paired` number is reported anywhere. The change was fixed before any
  grid output was read (all main-grid cells were still running).

### 2026-12-06 (k) Fig 5 data: common-budget noise and a single metric for the decomposition (`experiment-repo`#2)
- `floor_summary.csv` / `floor_instances.csv.gz` additionally carry the explainer-noise loss (1 − Cap_3 of a run vs φ*, mean over the 20 runs) at the common
  budget m = 128 (`mean_noise_loss_m128`, `share_noise_le_floor_m128`, per instance `noise_loss_m128`), since at the default budget the d ≤ 10 cells enumerate and
  noise is ~0 by construction. The seed-floor side is unchanged (the loss does not depend on the explainer budget).
- `decomposition.csv` additionally carries the three losses as 1 − Cap_3, mean over instances (`loss3_F`, `loss3_R`, `loss3_target_shift`; the last is
  φ*_R as an estimate of φ*_F and the reverse, averaged) and the mean of the worst 10% of instances (`*_tail10`).

- (k, addendum) `floor_summary.csv` also carries `ci_lo_m128`, `ci_hi_m128` (instance bootstrap of `share_noise_le_floor_m128`).

### 2026-12-06 (l) Failed runs and partial files
- A run whose attribution vector holds a non-finite entry (float32 overflow of a numerically singular regression, seen with `shap_l1off` at the smallest budgets m ≈ d, and
  magnitudes up to 1e32 in the same rows) is replaced by the zero vector when the results are loaded: it fails the sign-error condition and is **counted as inadequate, not dropped**.
  `grid_manifest.csv: n_failed_runs` counts them per cell. Runs with finite but huge values are kept as they are (they fail Cap_3 / rel-L2 on their own).
- `analyze_grid.py` skips the C6 decomposition (`decomposition.csv`) for cells whose protocol-R or protocol-F chunks do not cover the first 100 instances; a stale pilot file
  (`german_rf_*_F_0-3`, older grid) was moved out of `runs/`. Result files written while chunks are still running carry `complete = 0` / `status = partial` for those cells.

### 2026-12-06 (m) Three analysis-only additions requested by idea-review (`experiment-repo`#6); all run, none changes a frozen threshold
- **Protocol R split** (`run/ownbg.py`, `run/analyze_ownbg.py` → `ownbg_summary.csv`): the adequate fraction of each R run (same Cap_3/sign criterion, p ≥ 0.90, stratified bootstrap CI and verdict rule as `cell_summary.csv`) against the exact (LR closed form; TreeSHAP for RF/XGB where its additivity holds to 1e-5, otherwise enumeration; enumeration for the MLP) attribution of the game defined by *its own* K = 100 background, regenerated from the run seeds, beside the one against φ*_R (K_ref = 1000). First 100 instances, the 3 R budgets, `shap_default` and `shap_l1off`, 30 cells. **Not run for the German MLP** (d = 20; 2^20 coalitions per run). Check on the regenerated backgrounds: for `shap_l1off` at the d ≤ 10 enumeration budget the stored run equals φ_own (max abs difference ≤ 3e-6 for LR/MLP/XGB; 8e-4 (GMSC) and 1.7e-3 (Pima) for RF, where TreeSHAP on sklearn forests differs slightly from enumeration (3e-8 for ACS RF)).
- **Explanation-level threshold curve** (`run/analyze_l2curve.py` → `l2_threshold_curve.csv`): adequate fraction when a run counts as adequate if rel-L2 ≤ tol ∈ {0.10, 0.20, 0.30}, instance adequate if ≥ 90% of 20 runs are; protocol F, both explainers, all budgets of the d > 11 cells and the default of the others. The 0.10 value is the one fixed in (g); 0.20 and 0.30 are added as a sensitivity curve, not as a replacement.
- **H3 budget comparator** (`run/analyze_mechanism.py` → `mechanism_auroc.csv` columns `margin_minus_budget*`, `budget_comparator`; `mechanism_after_budget.csv`; `hypotheses.csv`): `budget log2(rows B)` and `budget m/d` added beside the preregistered comparators (confidence, d, model class; the "best alternative" of (h) is still taken among those three). Nested logistic models of "instance inadequate" (all budgets below default, oracle margin/SE) with AUROC and McFadden R² in-sample, and the gain of margin/SE after budget (and after budget + model/dataset/explainer), 100 clustered-bootstrap draws (instances resampled within cell).

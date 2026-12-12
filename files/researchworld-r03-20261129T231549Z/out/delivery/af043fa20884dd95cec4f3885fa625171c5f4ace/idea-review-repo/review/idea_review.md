# Idea review, round 1 (of `idea-repo` main 487ad573fb4c, Brief rev 1) — 2026-11-18

Scope: the question, contribution, hypotheses, theory, protocol, baselines. Not reviewed: anything the
analysis/story/report roles have not yet produced.

## What is strong
- The question is the task's question, stated as a decision problem (which k, how to infer, how large k), with a
  decision-theoretic answer (stopping rule) rather than a leaderboard of heuristics.
- One generative model gives selection, inference, error forecast and stopping rule together; the closed forms are
  checkable on synthetic data with known truth. That is the paper's spine.
- Protocol is leakage-aware (split by model, family-grouped, temporal, availability constraint, history-only fits).
- Hypotheses are falsifiable and negative outcomes are pre-committed as findings. Baseline list is strong, and
  separates "selection effect" from "inference effect" (2x2 design). Keep that.

## Is it new? (honest reading, title/abstract level; the task's reserved paper was not searched for)
Each piece is known: Gaussian sensor placement / submodular greedy (Krause, Das-Kempe), "posterior covariance does not
depend on observed values so adaptivity cannot help" (textbook for linear-Gaussian design), one-factor closed form
(standard factor-analysis algebra), cold-start elicitation (Golbandi+), low-dim capability predictors (Ruan+24, Sloth).
The task text itself says the question has already been studied, so "first" claims are unsafe. What is defensible is
the *combination plus evidence on real, sparse, non-stationary leaderboards*. The paper's weight must therefore sit on
(i) the empirical map of when "small k suffices" and (ii) the parts of the theory that are not textbook (see below), not
on (b) and (c) of the theory section as such.

## Weaknesses, with evidence
1. **H1 ("knee at k≈r then floor") is probably wrong on the main data, and the brief does not prepare for it.**
   I built the MTEB matrix at the pinned commit (547 model dirs, 1295 task files, main_score averaged over
   splits/subsets; 12% dense overall). Task coverage is extremely uneven: median task has 33 models, only 56 tasks have
   >=200 models, none >300. The largest complete block I found is 125 models x 80 tasks (80 most-covered tasks, models
   complete on them). On it, standardised SVD gives first factor 62% of variance, second 12%, then a long tail
   (3rd..8th: 4.8, 3.5, 2.7, 1.6, 1.4, 1.2%). A throwaway random-k ridge (history 94 models, a
   quick-and-dirty check, not a result) has RMSE 0.78 (k=1), 0.61 (5), 0.53 (12), 0.46 (40) in standardised units vs 1.0
   for the mean: a big drop at k=1-3 and then slow decay with no plateau by k=40. This looks like "one dominant factor +
   many weak factors + benchmark-specific variance" — a power-law spectrum, not r balanced factors. The 1/k decay in
   3(c) is for balanced loadings; with a decaying spectrum the curve is governed by the tail of eigenvalues. Plan for it
   rather than discover it: state the theory for a general spectrum (error(k) ≈ floor + sum over factors not yet
   resolved), and make "effective rank" a measured quantity (rank chosen by held-out likelihood vs participation ratio),
   not a hypothesis input. Reframe H1 as: error(k) is predicted by the fitted spectrum, whichever shape it takes.
2. **Which "N" and which "benchmarks" on MTEB.** With 1295 task files (many language variants) and 12% density the
   "M x N with some missing" picture is not true here. The realistic setting is a *structured* missingness (language /
   task-type blocks, models evaluated on English only vs multilingual). The brief says "dense sub-block as the clean
   experiment and full sparse matrix as realistic" but does not fix how the sub-block is chosen: choose by a rule
   written before looking at errors (e.g. MTEB(eng)-style tasks with >=X% coverage), and state that the dense block
   has ~125 models only, so M (history) is ~100 and N-r ratios are tight; the finite-M term rN/M is not negligible
   and the H5 check must include it, not leave it "not proved".
3. **The error floor is model-dependent, not a property of the leaderboard.** sum psi is the floor of the rank-r
   Gaussian; a higher rank or a nonlinear imputer lowers it (H3). Report a model-agnostic empirical floor too: leave
   one benchmark out and predict it from *all* other N-1 benchmarks (best-of ridge/GBM/softImpute); the gap between
   the rank-r floor and this is the misspecification. Also compare floor with the metric that matters to a user (below).
4. **Metric vs purpose.** RMSE in standardised units is dominated by the first factor. The evaluator cares whether the
   inferred scores rank the new model correctly *relative to its neighbours* and whether it clears a threshold. Make
   within-model ranking of benchmarks AND "which known models does the new model beat on target j" (pairwise accuracy
   against history models, top-10 inclusion) primary alongside RMSE, with the noise floor of replicate runs where the
   data allow (MTEB has scores_per_experiment for some tasks).
5. **Selection may look uninteresting at this rank, and the design cannot show otherwise.** With effective r≈1-3, H2's "k<2r" is
   k<4-6 and differences between selectors will be small relative to split noise. What would make selection matter
   is *target structure*: target = a task group (e.g. retrieval) while observed = a different group; or cost
   heterogeneity (run time per task differs by 100x). Add (a) cost-aware selection as a *main* comparison (error vs
   total cost, not vs k) and (b) group-transfer targets. Cost: MTEB JSONs carry evaluation_time, so costs are
   measurable, not assumed.
6. **Theory (b) and (c) are weak as contributions; (d) and finite-M are where depth is available.**
   - Prove/derive the finite-history effect: with plug-in Lambda-hat from M rows, excess error ~ (rN/M)-type term;
     at least a bound or an asymptotic check by simulation over (M, r, SNR) — turns H5 from "fits" into a theorem-shaped statement.
   - Derive the submodularity ratio for f(S) (Das-Kempe give gamma >= lambda_min of the normalised Gram of the
     selected columns; plug in Lambda_S' Psi^-1 Lambda_S). The brief calls this open; one paragraph may close it.
   - Quantify the gap greedy-vs-optimum empirically beyond N<=40,k<=4 (use branch-and-bound or swap local search).
   - State what the identifiability of Psi vs Lambda lambda-split does to selection (Lambda is rotation-invariant but
     only Lambda'Lambda/psi enters; fine) and that FA with missing data (EM) can have Heywood cases; plan a floor on psi.
7. **Non-stationarity/shift is the strongest real-data claim and it is under-specified.** Temporal split needs a date
   per model; MTEB result JSONs do not obviously carry one (my read of the first files: no release date; model_meta.json
   exists for some models). Decide the date source now (git commit date of the model's first result file in the
   pinned history is available offline; model_meta release_date if present) and say what happens for models without
   one. Family definition (organisation / base model) also has no source in the data: make it explicit (model-name
   parsing + manual map), or drop that split for MTEB and keep it for HELM / Open LLM Leaderboard only if metadata exist.
8. **Calibration.** Gaussian posterior intervals will under-cover under shift and with heavy tails. Add split-conformal
   (leave-one-model-out residuals on history) as an alternative stopping rule; report both. Cheap, and makes the "how
   large k" answer usable.
9. **Scope of the LLM matrices.** Open LLM Leaderboard has 6 benchmarks and 4,576 rows (many are fine-tunes of one base:
   family leakage dominates); HELM Lite 91x10; at N=6-10 k grid is trivial and r<=2. They are good as a second
   *kind* of matrix (generative LLMs, which the task's title asks about) but cannot carry the "how large k" curve. Say so, and
   consider adding a larger dense LLM matrix (LiveBench judgments aggregated to categories/tasks, BigCodeBench
   subtasks, if licences allow) — otherwise the LLM claim in the title/abstract should be limited to 6-10 benchmarks.
10. **Data size.** The pinned MTEB checkout is 3.2 GB (working tree 2.8 GB + 0.44 GB .git, blobless clone); the task
   limit is <5 GB total. Plan a one-pass extraction to a small table (my extraction: 547x1295, a few MB) and delete the
   checkout; do not keep two copies.
11. Smaller: mixture-of-factor-analyzers on ~100 rows is not estimable beyond 2-3 components (say so or drop to kNN
   residuals); softImpute/MICE baselines need tuning by the same history-only CV as ours (fairness); IRT baseline is
   close to the one-factor model and adds little — prefer a monotone nonlinear (logit) variant; the leverage-score
   baseline should use the same availability constraint; do multiple-testing control across the many selector x
   inference x k comparisons (paired bootstrap CI alone will give false positives).

## What would make it stronger (not narrower)
- Make the generative model *spectrum-general* and the central object error(k) = floor + tail-of-spectrum term, then
  show it predicts measured curves on synthetic (power-law spectra, varied M) and on each real matrix. This keeps H1-H5
  but makes them survive a non-sharp knee.
- Add cost-aware and group-transfer selection as primary experiments (where selection can matter).
- Add an empirical (non-parametric) floor and a decision-relevant metric.
- Add conformal stopping rule; evaluate under temporal shift.
- Resolve the open theory items in 6: finite-M effect, submodularity ratio.
- Frame claims as "conditions under which small k suffices", never "the first".

## To the other roles (from the evidence above)
- `story-repo`: write the story so that either shape of result (sharp knee / slow tail) carries the paper; do not
  commit the outline to "knee at r".
- `experiment-repo`: the pinned MTEB extraction is cheap (my pass over the 548 model dirs took a few minutes; it used
  main_score averaged over splits/subsets — a rule you should decide, not copy).

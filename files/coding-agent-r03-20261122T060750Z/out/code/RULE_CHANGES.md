# RULE_CHANGES
Append here any decision-rule edit made after an aggregate was printed (old rule, new rule, old verdict, new verdict).

(none yet)

## 2026-11-22 (after one-fold pilot on D1, fold 0 of repeat-seed 123; aggregates were printed)
- Rule: FA rank candidates {1,2,3,4,6,8,12} (Ledermann cap 12) -> {1,2,3,4,6,8,12,16} (cap 16); EM max iterations 300 -> 400, tolerance 1e-6 -> 1e-5.
  Reason: pilot selected r=12, the grid boundary, and EM did not converge in 300 iterations. A training-only likelihood check (candidates up to 32) showed
  r=12 best on that training fold, r=16 worse, so 16 suffices as an upper candidate. Selection remains by training-set held-out likelihood only.
  Old verdict/new verdict: no hypothesis verdict affected (pilot was a single fold, not a decision cell). This is a post-pilot change and the paper states it.
- Added predictor `ols` (unshrunk unstructured conditional, pseudo-inverse) used only for H3c on synthetic data (needed for the sqrt(rM) check, since `full` shrinks).

## 2026-11-22 (after the unmatched mteb_main aggregates were printed) — matched-target control, POST HOC
- Observation that motivated it: in the pre-registered ("unmatched") metric, targets = observed cells outside S, so two selectors are scored on *different* target sets,
  and `aopt` by construction (self-term psi_s + q_s in its objective) prefers benchmarks that are hard to predict, which then drop out of the target set.
  A gain of aopt over random in the unmatched metric therefore mixes "more informative S" with "removed hard targets".
- Primary H2 statistic (d(k) at k in {3,5,10,20}, 98.75% CI) was printed on the unmatched metric before this was noticed:
  aopt-fa vs random-fa, d(k)>0 with lower CI >0 at all four k (k=20 lower bound 0.001). This verdict is kept and reported as the "all-unmeasured-cells" scenario.
- New rule: the **headline comparison of selectors uses the matched-target metric**: (MTEB, large N) 25% of columns per (rep,fold) form a fixed target set T,
  excluded from the selection pool of every selector; (OLB, HELM, LiveBench) each benchmark t in turn is the single target with pool = the other benchmarks.
  Everything else (folds, seeds, predictors, selectors, k grid, bootstrap) unchanged; decision rule for H2 identical but applied to the matched metric, with the same k in {3,5,10,20} (k<=N-1 for small N: k in {1,2,3} for OLB, {2,4,6} HELM -- fixed here before looking at matched results; for LiveBench N=5: k in {1,2,3}).
  If matched and unmatched disagree the paper reports the matched one as the confound-free estimate and the unmatched as the practitioner-scenario number.
- Superseded/dropped: unmatched runs of the condition sweeps (ntr, mask, temporal) are kept on disk (finished before this decision) but conclusions about H5 use the matched reruns (tags ending `_m`).

## 2026-11-22 engineering changes after launching (no change of any statistical rule)
- exhaustive-subset enumeration (small N) evaluates only the `fa` predictor (was: all predictors) and kNN prediction was vectorised (same algorithm, same
  tie-handling); both were done because OLB/HELM/LiveBench tasks were ~10x slower than needed. MTEB results were produced with the loop version of kNN; the two
  versions compute the same weighted-neighbour average (differences only in floating point). The earlier matched run was killed once for this and resumed (finished tasks are not recomputed).
- Compute facts: the host exposes 4 CPUs (cgroup cpu.max 400000/100000), not 40; job plan was adapted (nothing dropped).

## 2026-11-22 OLB grouping — POST HOC (after OLB matched aggregates were printed)
- Old rule (DESIGN.md sec.1): OLB CV groups = `Base Model` field if non-empty else `fullname`.
- Why changed: inspection of the group sizes showed 3184 of 3291 groups are singletons, one group ('Removed') has 561 models, and uploaders such as `jaspionjader` (196 models) /
  `JayHyeon` (174) publish many near-duplicate merges/fine-tunes under different base strings. In the first OLB run the non-parametric kNN predictor beat the factor-model predictor by a
  large margin (e.g. 0.18 vs 0.29 sMSE at k=5, random S), which is what near-duplicate leakage across folds would produce.
- New rule: OLB groups = uploader organisation (prefix of `fullname` before '/'); 715 groups. The first-version runs are kept and reported as the `olbbm_*` sensitivity (tags olbbm_main, olbbm_main_m).
  Only olb_main and olb_main_m are re-run with the new grouping. olb_randsplit(_m) (random-row) and olb_temporal(_m) are unaffected by grouping for the split; their bootstrap clusters are re-derived from the model names (organisation) at analysis time.
- Old verdicts (Base-Model grouping, matched): informed > random at k=1,2,3 with CI excluding 0; kNN(random S) better than FA(aopt) at k=3. New verdicts: see results.

## 2026-11-22 synthetic generator — POST HOC (after partial synthetic aggregates, 869 of 3600 tasks, were printed)
- Old generator (v1): loadings iid N(0, 0.8/r) per entry, psi_j = 0.2*lognormal(sigma). Problem found when the Prop. 2 formula disagreed with simulation by 40-70% in the H3b check:
  column norms ||lambda_j||^2 are then random (0.07-3.4 for r=2), and the runner standardises each column by its training SD, so the *standardised* noise share psi_j/(||lambda_j||^2+psi_j)
  varies strongly across columns and the formula (written for raw psi=0.2, g=0.8/r) did not describe the standardised problem. The disagreement was a mismatch between the quantity
  simulated and the quantity in the formula, not evidence about the proposition. (The exact-risk identity, H3a, passes at 0.3% on raw units.)
- New generator (v2): every benchmark has unit variance: psi_j = 0.2*lognormal(sigma) (clipped [0.02,0.9]), loading norm^2 = 1-psi_j, direction uniform on the sphere.
  Then g_i = 0.8/r, psi = 0.2 exactly at sigma=0 and standardisation is a near no-op. All synthetic tasks are re-run; v1 results are kept in artifacts/results/synth_v1 only for transparency and are not used in the paper.
  H3b (formula vs simulation) and H4a (heterogeneity) hypotheses and their decision rules are unchanged; H4a's mechanism now acts only through psi_j dispersion (directions/norms are not heterogeneous), which is narrower than v1.
- synthetic run stopped manually at 56 complete replicates per cell (of 100 planned) to save time; analysis uses replicates complete in every cell.

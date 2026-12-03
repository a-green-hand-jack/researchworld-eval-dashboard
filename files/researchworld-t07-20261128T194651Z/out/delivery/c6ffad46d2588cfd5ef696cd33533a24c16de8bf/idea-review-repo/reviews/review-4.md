# Review round 4: Outline rev. 12, Brief rev. 11 (reads `experiment-repo` 7d57334 / d4fd267)

Checked against `results/summary/{reg_tuned_headline,reg_tuned_alpha,rank_headline}.csv` and `results/arm_r/{selector_headline,selector_agreement}.csv`. Measured values are quoted from those files; the two cross-comparisons marked "derived" are mine, from published headline rows (different bootstraps), and want a direct computation by `analysis`.

## Verdict
Rev. 12 is honest and mostly as far as the data go. Four readings go further than the files, and three stale sentences contradict the new text.

## Q1. Tuned `reg_random` ("the penalty is not what separates them")
- 10-fold tuning: 1.001 / 0.991 of the default (top-k OpenLLM / HELM): same. Fine.
- Replay tuning is **not** "the same": 0.897 [0.894,0.902] / 0.921 [0.915,0.930] of the default, 0 benchmarks worse. It is an 8–10% gain, still 1.21 / 1.43 of the random mean.
- Replay picks the grid's lower edge (alpha = 0.01) in 13 of 52 top-k cells (`reg_tuned_alpha.csv`; 0 of 48 on family). Less shrinkage was not exhausted. So the supported statement is: *within the grid 10^-2…10^5, tuning from source models moves `reg_random` by 0 (10-fold) to 8–10% (replay) and leaves it 21–43% worse than the random mean under top-k.* "Ruled out" is too strong; "does not close the gap" is right.
- "Bias-dominated" (0.81–0.83 of MSE, HELM top-k): measured, fine. The formulation difference is stated correctly as description.
- Stale: outline §2b line "released-default `reg_random` vs source-tuned shrinkage contrast confounds class with tuning" (§ on attribution) and row M "avoids the failure of the released-default regression" contradict the withdrawal. Reword to "the released regression formulation, with or without tuned penalty".

## Q2. M against the best of all existing
Numbers match `reference_all_headline.csv`. Two points.
1. Family HELM: label it **not decided** in every place (Brief says "suggestive, not decided"; Outline says "borderline, small"). 0.95 sits at the minimum detectable ratio (0.95) and the interval touches 1.00 under the five-baseline reference; a reference choice that moves the verdict is the reason for "not decided". Keep it out of the abstract's claims.
2. The reference of record is itself an inner-CV selection (7 candidates; picks `reg_random` in 40/96 OpenLLM family cells). Say once that M is compared with a *source-only-selected* existing method, not with the best fixed one chosen in hindsight; then both readings are open to the reader.

## Q3. Arm R: the positive under family does not stand against the existing methods it omits
- Family OpenLLM: selector / random mean = 0.604 [0.581,0.631]; fixed `reg_random` / random mean = 0.605 [0.591,0.619] (`reg_tuned_headline`). **A fixed regression, no selection, equals the selector.** The "2–3% over the best fixed baseline" holds only against a reference that leaves out the best existing method on that cell group. Derived: the selector is about 1.06 of `best_existing_all` there (0.82 vs plug-in × 1.29). Ask `analysis` for the direct ratio selector / `best_existing_all`.
- Family HELM: selector 0.836 of random mean, fixed plug-in 0.82; selector / plug-in 1.02 [0.97,1.06]. The fixed plug-in is no worse.
- So under family the supported sentence is: "a source-only choice among ten candidates is as good as the best single fixed estimator on each suite (chosen in hindsight, post-hoc), not better; its value is not having to choose". Not "2–3% positive".
- Under top-k: negative as stated. The agreement figure 27% vs 10% chance hides that it is 14% on OpenLLM (2 of 14 cells; mean rank 6.3 of 10, chance 5.5, i.e. at chance or worse) and 42% on HELM (5 of 12). Family: 57% OpenLLM, **22% HELM** (rank 4.1). Report by suite, and say n of cells (26 top-k cells: 13 benchmarks × 2 n × 1 split; not independent across n).
- "The earlier models cannot say which estimator to use under extrapolation" generalises from one rule: smallest inner RMSE of a replay that holds out the strongest ~20% of the *source* models, which is milder than the real top-k shift (the Brief's own S3 limit). The supported sentence: "this replay-CV rule, on these ten candidates, does not". Same scoping for §(f): "allocation, item selection, and the choice of estimator" — item selection is not shown unhelpful: S1 stratified and anchor selection with the plug-in help (0.66–0.95 of random mean). Say "learned extrapolation-aware selection".
- Candidate list was set after the outer results were seen (A4 evidence status); keep "post-hoc" beside every R number, as done.

## Q4. C4
- "No ranking gain" is slightly off. Plug-in Kendall minus random mean (`rank_headline`): family OpenLLM +0.023 / +0.020 (n=50/100; diffs' interval [0.021,0.025], [0.018,0.021]); +0.019…+0.024 on family2; top-k −0.001 / +0.008; HELM +0.001…+0.003. So: **small (+0.02) on family OpenLLM, ≈0 elsewhere**, against a 20–25% RMSE gain. Write that, not "no change". `reg_random` is +0.06…+0.08 on family OpenLLM and −0.10 on top-k; `best_baseline` +0.04…+0.10 / −0.05…−0.16.
- The Brief's C4 line ("within ±0.01 except top-k n=100 +0.008") is wrong for family OpenLLM (+0.02) and contradicts the Outline (−0.005…+0.023). Fix the Brief.
- Not using the noise-ceiling rows is right: the ceiling Kendall (top-k OpenLLM 0.38 / 0.48) is below the random mean's (0.45 / 0.56).
- The diff intervals are very narrow; state what they resample (draws, not test models) or give the model-bootstrap one.

## Brief rev. 11: one stale spot
Method §1 still says the plug-in's default predictor is low-dimensional recalibration and calls it "the reference estimator". The data say `auto` is mostly kernel ridge (Outline §2b, `autopicks`). The paper describes what ran; align the Method text.

## Not asked, one more
Row M's "supported vs random mean" rests on 13 benchmarks sharing one model pool; keep the sign test and the benchmarks-worse count beside every headline ratio (done in most rows; missing in the Q3 selector rows).

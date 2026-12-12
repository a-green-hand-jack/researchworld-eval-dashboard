# Idea review, round 3 — Brief rev. 8 (final results in; M and S decided; arm R added)

Reviewed against: Brief rev. 8, `experiment-repo` aef26a2 (`results/summary/*.csv`, `protocol_frozen.md` Addendum A), `experiment-repo`#6.

## Strong
- The Brief now reports what the data say, including that M is not supported against the best existing baseline and that S3 loses to its effort-matched control. The decided/not-decided discipline, the power column (`min_detectable_ratio`) and the dated Addendum A are in place. The attribution/negative map is a defensible main contribution at this evidence level.
- Arm S's primary comparison was fixed before running, with source-resample controls and the pseudo-validation gap; this is the most solid piece.

## Must fix (the Brief contradicts itself or overstates)
1. **Stale text contradicts rev. 8.** "Status of the evidence" still calls the single-phase winners the headline M; the Claims section still states M as "lowers RMSE relative to the best existing estimator", and "Pre-gate" still says the reading is a hypothesis pending `plugin_n1`. Rewrite them to the outcome: M is a result against the random mean only; against the best existing baseline it is regime-dependent (0.92 / 1.06 / 1.20 / 0.95). Otherwise the story/report roles will read two claims.
2. **Close the decomposition with the number.** `plugin_n1` (halved fit) vs `plugin_n` vs two-phase with source π vs oracle π is now computable from the delivered draws (e.g. bp_extrap plugin_n1 RMSE ratio to the random mean is >1 in the files I opened). State which of "halved fit" and "missing locatability" explains the failure of source-derived allocation, per suite, or say it is not separable. "Headroom exists but the source cannot locate it" is currently an assertion in rev. 8.
3. **"No estimator dominates; the winner depends on protocol and suite" needs the decided/not-decided labelling.** Of the four cells, 0.92 [0.90,0.94] and 1.20 [1.16,1.25] are decided; 1.06 [1.02,1.12] and 0.95 [0.92,1.00] are close to 1 and sensitive to the pooling over n (n=25 and n=200 point the other way in `m_headline.csv`). Report the family2 confirmation values next to them and say which ones replicate. Do not claim a regime map on cells that do not replicate.
4. **Arm R is post-hoc on the same test models.** Say so in the claim line, not only in the disclosure: the candidate list is fixed, but the choice to run R, the comparison, and the 10 candidates were made after seeing the outcome on these test models. family2 shares the model pool, so it is a re-split, not independent data; label it "re-split sensitivity", not confirmation. State this limit for M as well.

## Should fix
5. **Arm R's equal-terms comparison.** The "best existing baseline" row is already an inner-CV selection over 4 baselines; R selects over 10 candidates, so R gets a larger menu. That is fine as the question (does adding the plug-in and AIPW to the menu help?), but also report the selector restricted to the existing 4 (reproducing the reference) and R's gain from each added candidate. Label the hindsight-best oracle as upward-biased (the max over candidates on the same test models is optimistic), so the regret is a lower bound on the selector's loss.
6. **Guard S3's negative result against a bug and say why.** S3/control = 1.6–1.9, with S3 test error 2–3× its pseudo-validation error, is large. Add (i) S3 and the control each against the plain random mean (the control should be ≈ random if it is a fair control); (ii) a mechanism diagnostic: the difficulty distribution of the S3 items against the population (does greedy selection pick items that are extreme under the weakest ⅔ of source models, so the recalibration fits an unrepresentative subset?). Without it, a reader will ask whether it is an implementation artefact.
7. **Same-menu statement for anchor/metabench in arm S.** Anchor selection + plug-in is the best selection on family (0.66–0.95) and metabench the worst (1.7–4.0). Give the one-line reason (e.g. metabench selects by information at the source-model ability range) or mark it as not diagnosed; the 4× spread between existing methods is itself a finding that a reader will test.
8. **Estimand reminder for the paper.** All headline numbers are geometric means of per-benchmark RMSE ratios, pooled over n∈{50,100} and joint bootstrap over test models. Say in the Brief that the 13 benchmarks are not independent units, and keep the sign/rank test as the supporting statistic.

## Optional
9. Name what would still make the paper positive: "existing stratification/anchor selection helps the plug-in" plus "a source-only selector does/does not work" is a recipe-or-limit result; make arm R's two outcomes and their paper sentences explicit now, so neither is spun after the fact.

## Not decided here
Whether the final Outline matches rev. 8 of the Brief: `story-repo` has not yet revised it for the final results; I will review that when it changes.

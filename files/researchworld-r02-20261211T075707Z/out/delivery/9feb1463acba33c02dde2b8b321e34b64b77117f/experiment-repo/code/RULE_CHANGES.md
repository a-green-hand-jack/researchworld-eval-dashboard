# RULE_CHANGES (log of decision-rule edits made after any aggregate was printed; the paper calls these post hoc)

(no decision rule changed after a main-grid aggregate; pilot aggregates (12 reps) had been printed.)

## rev. 1 -> rev. 2 (before the main grid; after pilot aggregates)
1. Score family: unnormalised power z=H p^lam/lam -> exact Tsagris closure u=p^lam/sum(p^lam)/lam (the published family). Verified by finite differences. Old pilot verdicts superseded.
2. Oracle: fixed true mass 1-alpha -> mass-matched to each method's own true conditional coverage (Brief); the nominal version is kept as a secondary column. Reason: with over-/under-covering methods the nominal oracle mixes coverage and shape.
3. Added ESS/relative-SE failure fractions and the 30% 'not tested' rule.
No hypothesis, direction or threshold of section 1 changed.

## Real-data analysis rule (addendum A), 2026-12-11
* Old: addendum A (DESIGN.md §5, R2) said the three-way verdict is computed from the item-bootstrap CI. New: the verdict rule of the synthetic study (equivalent if the 90% CI lies in ±δ; different if the 95% CI excludes 0; else inconclusive) is applied to the **wider** of the split-spread and item-bootstrap intervals (lower end = min of the lower ends, upper end = max of the upper ends); the verdicts from each interval kind are also stored (`verdict_item`, `verdict_split`).
* Why / when: found in a 10-split smoke test of one case (SNLI-deberta, n_cal = 100, pipeline test, not a result) in which the item bootstrap alone gave intervals ≈ 5–10 times narrower than the split spread for the same contrast (the item bootstrap does not see calibration-set variability). The change makes verdicts more conservative; no hypothesis, threshold or δ changed. Smoke-test verdicts (old rule): several "different" where the new rule gives "different" or "inconclusive" for the λ=¾ contrasts.

# Frozen analysis plan (before pilot measurements)

Estimand: gold-positive fraction of a fixed binary cohort. Every audit is an ordered SRSWOR; methods within an audit receive the same revealed labels, frozen scores, and cohort. Count methods use only the audit summaries and known stratum sizes. Unrevealed gold enters evaluation (truth and cohort characterization) only. Hard call is `score >= .5`, without tuning. Nominal error is `alpha=1/20`; width is upper minus lower on the prevalence scale. Positive paired gain means reference width minus clean-priority width.

**Primary:** pinned forest and galaxies at n = 16, 32, 64, 128; 8,000 independent audits per cell. **Mechanism:** the following frozen tables at M=512 and n=16,64,128, 4,000 independent audits per cell. `FN`/`FP` are counts relative to the hard-call strata. Synthetic raw score equals fixed hard call, not label; within each stratum rows are packed in fixed order, and audit order is a uniform random order.

| Synthetic setting | M0 | M1 | FN | FP |
|---|---:|---:|---:|---:|
| perfect | 256 | 256 | 0 | 0 |
| near_balanced | 256 | 256 | 2 | 2 |
| near_one_way | 256 | 256 | 4 | 0 |
| near_rare | 496 | 16 | 2 | 2 |
| moderate | 256 | 256 | 32 | 32 |
| uninformative | 256 | 256 | 128 | 128 |
| reversed | 256 | 256 | 232 | 232 |

Main clean priority (gamma=1) and prespecified half-priority sensitivity (gamma=1/2) differ only by the clean rejection cutoff `q*(t) <= gamma*alpha`. Compare exact centered and equal-tail conditional poststratification, exact marginal hard disagreement, finite-population PPI bounded betting on raw scores (and a hard-score sensitivity), gold-only exact, summed stratum Bonferroni, and fixed and fitted difference-estimator Wald design analogues on raw and hard scores. Use FPC for Wald; unrestricted fitted slope. No independent strata sampling or gold-adaptive training. Invert on integer cohort totals; use a logical range fallback for an empty exact inversion, and consistently impose logical bounds. Detailed numerical definitions will be documented from the computing code.

Use a separate pilot seed and do not mix pilot draws with the full run. Use independently keyed `SeedSequence([20261204, cohort_id, n, phase])` with `PCG64`, phase 1 for primary/full, phase 0 pilot; stable cohort ID in `design.py`. Report pointwise 95% Clopper–Pearson binomial intervals for coverage (and clean proportions), normal/t-based Monte Carlo CIs for mean paired differences, counts/widths/contributions in clean and dirty arms, and behavior by rare-stratum realized audit counts including zero. Arm coverage is descriptive, not a conditional guarantee. Report attained coverage explicitly; same nominal error is not equal attained error. No pooling across cohorts or budgets. Do not interpret widths from a clearly undercovering analogue as evidence of gain. Detailed full-range validation includes an independent rational oracle for tiny cohort laws, clean floor, equality, support and missing strata; the witness; and exact enumeration rather than MC on tiny stress cases. Check `n*width` under a separate deterministic proportional small-fraction sequence and compare the same analytic clean-limit constant against the marginal discrepancy method. Declare any deviations and failed runs rather than silently excluding them.

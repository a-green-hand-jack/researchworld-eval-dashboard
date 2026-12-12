# Executed real-panel evidence

## Cell and verification

`mmlu_pro_qwen`, locked balanced MMLU-Pro test frame (3,500 items), 32 prompts on pinned Qwen2.5-0.5B-Instruct Q4_0, n=112 tuning (8/subject), disjoint complement 3,388, 20,000 draws. The same locked winner and the same default are used on tuning and complement; fresh audits of 224, 896, or 1,792 paired questions share within-stratum permutation prefixes across methods. No change to the locked panel, prompts, thresholds or replay budgets. `EXECUTION.md` records decoder placement changes and measured cost; conditions and uncertainty conventions are in `SCHEMA.md`, with producer functions in `CODE_TO_TEXT.md`. Results below are randomization summaries for this one fixed panel, model and library, not for a benchmark population.

`cases/real/` contains all locked draws, allocations, and reports; `generated/predictions.jsonl.gz` is the accepted answer matrix. `verify_real.py` independently reproduced 128 locks in each of the three real frames (384 total), checked all result keys and linked reference truths, checked 307,200 sensitivity cases and 524,288 BBC bootstrap draws, and read the primary headline means, reversals, variance identities and declaration counts back from raw cases. See `generated/real_verification.txt`. All locked replays took 53.65 s wall and 319.92 process CPU seconds in seven tasks (`generated/real_analysis_runs.json`); summarization and verification are additional. The first all-in-one script completed replays and summaries but hit a Pandas local variable-resolution error in the supplemental CSV checker. The corrected verifier passed on the original unchanged cases and summaries.

## Transfer and the upgrade rule

| Endpoint | Mean tuning | Mean complement | Signed difference, pp (95% MC interval) |
|---|---:|---:|---:|
| Accuracy | 18.266% | 13.168% | +5.098 [5.062, 5.134] |
| Uplift | +4.936 pp | −0.176 pp | +5.112 [5.073, 5.150] |

At strict `>+1 pp`, 18,108/20,000 were tuning-positive/complement-nonpositive (90.54%, MC 90.13–90.94%), zero reversed the other way, and 1,892 were both nonpositive. All 18,108 tuning positives reversed. This primary panel **cannot** contain true alternatives at +1 pp under this design, rather than merely sampling none: default had 467/3,500 correct, best full-frame candidate #5 had 490. The tuning winner cannot lose to the default in tuning counts. Thus its complement uplift numerator cannot exceed the largest full-frame count margin, 23, yielding an upper bound of 23/3,388 = +0.679 pp. This is a property of this frozen panel and library, not information used by the reports. At threshold zero, there were 8,953 both positive, 10,080 tuning-only, 0 complement-only, and 967 both nonpositive.

There are 967 defaults (4.835%) and 19,033 nondefaults; at +1 pp the near group (within 2 pp of threshold) has 18,691 locks and the near-nondefault intersection has 17,724. +1 pp tuning-only counts in those last three groups are 18,108, 16,813 and 16,813 respectively. Same-lock mean uplift optimism is +5.371 pp in nondefault, +4.952 pp near, +5.222 pp near-nondefault. `results/{transfer,point_decisions}_summary.csv`, `cases/real/real_library_diagnostics.json`.

The 4,096-draw real grid at n=112 averaged within replay across frozen orders gives uplift reuse errors of 0, +2.70, +3.58, +4.46, +5.15 pp at K=1,4,8,16,32; K=32 at n=28,56,112,224,448 gives +10.24, +7.26, +5.15, +3.57, +2.52 pp. Duplicating the default gives exactly zero uplift error; changing real K changes library composition as well as size. The halves have uplift errors +5.16 and +5.12 pp; +1 pp reversals are 7,328 tune-only and 0 reverse in A, 6,243 tune-only and 41 reverse in B (each 8,192 draws; B has 1,363 true alternatives). Neither half is an independent benchmark. The BBC-style diagnostic uses reselection: 506,882 successful and 17,406 skipped out of 524,288 draws, mean distinct training rows 73.52 of 112, all 2,048 replays estimable. It is not an interval or replacement truth for the realized lock. `results/{grid,bbc}_summary.csv`.

## Matched variance comparison

| Fresh m | Prop variance (pp²) | Learned variance (pp²) | Oracle headroom (pp²) | Learned allocation error (pp²) | Learned relative saving (95% MC) | Oracle relative saving |
|---:|---:|---:|---:|---:|---:|---:|
| 224 | 5.37031 | 5.57634 | 0.08849 | 0.29452 | −3.84% [−3.87%, −3.80%] | +1.65% |
| 896 | 1.05743 | 1.11201 | 0.02259 | 0.07717 | −5.16% [−5.21%, −5.12%] | +2.14% |
| 1,792 | 0.33861 | 0.36580 | 0.01131 | 0.03850 | −8.03% [−8.10%, −7.96%] | +3.34% |

Averages of exact design variance over all locks, ratios of sums on those same locks. The oracle cannot reach the 10% material-saving criterion on this aggregate; the learned rule loses precision because its allocation error exceeds the available headroom. Pooled is closer to proportional but still loses (−1.80%, −2.24%, −3.50%). The 967 zero-variance/headroom cases are all defaults; near-nondefault savings for learned are −3.87%, −5.21%, −8.10%. Both disjoint halves have negative learned saving at both of their feasible budgets. `results/allocation_summary.csv`.

## Calibration and calls, all 20,000 locks at +1 pp (all null)

| Fresh m | Allocation | Uplift interval | Covered | Mean width (pp) | Calls (every one false) |
|---:|---|---|---:|---:|---:|
| 224 | proportional | Wald | 19,040 | 8.795 | 334 |
| 224 | learned | Wald | 19,034 | 8.959 | 346 |
| 224 | proportional | exact | 20,000 | 82.267 | 0 |
| 224 | learned | exact | 20,000 | 84.035 | 0 |
| 1,792 | proportional | Wald | 19,042 | 2.215 | 34 |
| 1,792 | learned | Wald | 19,082 | 2.303 | 32 |
| 1,792 | proportional | exact | 20,000 | 18.095 | 0 |
| 1,792 | learned | exact | 20,000 | 18.510 | 0 |

At 1,792 Wald, learned minus proportional paired false-call fraction is −0.01 pp (two-sided 95% MC interval [−0.119,+0.099] pp, 20 added and 22 lost). At 224 the difference is +0.06 pp ([−0.216,+0.336] pp, 153 added and 141 lost). All-lock Wald noncalls equal 20,000 minus calls; correct-positive rate among alternatives is undefined, not zero percent. Exact rows illustrate protection versus width, not decision superiority; all primary null-risk empirical limits pass but real positives cannot test power, and the rare-all-null synthetic fails the pre-score practical coverage criterion for both allocations. At zero threshold, m=1,792 Wald has 1,139 proportional vs 1,095 learned correct calls among 8,953 true alternatives and 122 vs 115 false calls among 11,047 true nulls; this is sensitivity, not evidence of positive-threshold superiority.

Among 17,724 near-nondefault locks, prop vs learned Wald coverage counts at 224 are 16,827 vs 16,817 and false calls 322 vs 336; at 1,792 coverage is 16,846 vs 16,870 and false calls 34 vs 32. Plain tuning-Wald uplift covers 15,412/20,000 and makes 4,299 false declarations; tuning max-t covers 19,594/20,000 with 253 false declarations; tuning exact covers 20,000/20,000 with zero calls, mean width 151.17 pp. These are separate two-sided coverage and one-sided declarations. `results/{report,paired_report,decision_gate}_summary.csv` contains full denominator and interval-family keys. No deployable audit uses reference outcomes.

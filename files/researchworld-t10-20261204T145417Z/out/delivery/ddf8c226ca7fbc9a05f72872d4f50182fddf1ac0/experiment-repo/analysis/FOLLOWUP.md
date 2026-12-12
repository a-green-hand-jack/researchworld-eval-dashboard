# Post-registration sensitivity: a simpler interval with the same clean floor

This comparator was specified after the primary run, before computing the follow-up (`FOLLOWUP_PLAN.md`). It neither replaces any registered result nor selects a method by the outcomes. The **same fixed cohorts** and budgets are drawn again with independent phase-2 seeds and the same number of repetitions. Repeating audits addresses Monte Carlo variation, not generalization to independent populations.

## Conditional hard-disagreement inversion

For audit discrepancy counts `a=X0`, `b=m1−X1`, let `A,B` be the cohort false-negative and false-positive counts. Conditional on realized hard-stratum audit sizes, the total number of observed discrepancies `D` is the sum of two independent hypergeometrics with discrepancy totals `A,B`. Test an allocation by its **inclusive lower tail** `P_{A,B}(D≤a+b | m)`. Retain a total `t` if some logically compatible allocation with `A−B=t−M1` has a tail greater than `1/20`. The true allocation is always logically compatible; its exact lower-tail test has rejection probability at most `1/20` conditional on `m`. Thus profiling controls conditional error without requiring good predictions.

At given `delta=t−M1`, the componentwise-smallest compatible allocation is `A=max(a,delta+b)`, `B=A−delta`. It maximizes the lower tail by stochastic monotonicity in the two error counts. On either side of `t=M1+a−b`, one error count stays at its observed minimum and the other grows as `t` moves away. Consequently the acceptance set is an interval and bisection over the logically possible integer totals gives its endpoints. At the center no additional errors exist and the p-value is one, so empty inversion cannot occur. At a clean audit this rule reduces exactly to the same two directional zero-hit inversions as clean priority. **The clean-floor construction is not unique**; our primary rule is one choice for handling dirty outcomes, and its empirical gains/losses must be attributed to the full ordering.

`followup.py:conditional_disagreement` uses exact integer weights/denominators, rejecting at equality, without asymptotic or floating-point approximation for this comparator. `validate_followup.py` independently enumerated 1,442 conditional designs, 35,574 associated allocation laws and 57,309 supported-total probability calculations. Literal maximization agreed with the minimizing-error allocation, accepted totals agreed with the fast inversion, all clean endpoints matched the registered priority method, and the minimum conditional coverage was exactly `19/20`. The same endpoints also matched for every sampled clean audit in the follow-up.

## Results on fresh audits of the fixed cohorts

At all eight public settings, priority was again wider than centered exact (−0.06 to −0.61 pp in paired gain, all pointwise 95% MC intervals below zero). Against the new **conditional** disagreement comparator, the priority rule was narrower by **3.95 to 17.43 pp** across public settings, with paired uncertainty excluding zero in all eight. Conditional disagreement attained 99.725–100%, versus 97.3125–99.40% for priority. These are same-guarantee/same-nominal—not equal attained coverage—comparisons; and **all** of the differences against conditional disagreement are contributed by dirty audits, since the clean endpoints coincide.

For perfect synthetic predictions all width differences between the two sharp rules are identically zero. **Near-perfect balanced** at n=64 reverses the public comparison: clean priority is wider than conditional hard disagreement by 3.90 pp (paired gain −3.90 [−4.04,−3.75]); both observed 100% coverage. The near-perfect **rare-stratum** n=64 cohort has the same exact clean probability but priority is narrower by 0.24 pp [+0.20,+0.28], also with 100% observed coverage for both. In moderate, uninformative and reversed settings, the one-sided conditional disagreement ordering can be much more conservative than the other two orderings. The closeness of the clean outcome does not identify which sharp method pays less on dirty outcomes.

`followup_results/followup.csv` contains all 29×3 cells, with matching per-audit runs under `followup_results/per_audit/`; `followup_results/run_ledger.json` records hashes/timings, and `followup_results/validation.json` is the exact-law check (no MC CIs). Units and signs match the main results: fractional width and gain = reference minus priority. `clean_contribution` and `dirty_contribution` use all replicates as the denominator. Both follow-up jobs requested on the managed compute service encountered connection errors before launch; the short public and synthetic runs were then completed synchronously on CPU using four workers. No cells or audits were dropped. Measured aggregate process CPU time is recorded in the ledger.

```bash
# After the environment and data steps in README.md:
mkdir -p reproduced/followup_audits reproduced/followup_summary
python analysis/followup.py run --data analysis/data --out reproduced/followup_audits --workers 4
python analysis/followup.py summarize --runs reproduced/followup_audits --out reproduced/followup_summary
python analysis/validate_followup.py --out reproduced/followup_summary/validation.json
```

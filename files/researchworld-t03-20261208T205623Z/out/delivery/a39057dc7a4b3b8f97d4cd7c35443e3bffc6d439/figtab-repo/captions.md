# Captions and notes (what each float is computed on)

Delivered to `figures/captions.md` of `paper-repo` with the floats. Written from the result files at paper-repo `dev`
9d36224 (the completed core sweep: 18 cells, 80 instances each = 60 pool + 20 boundary). The text states once what holds
for all results: interventional Shapley value, 100 background rows, output P(1), R = 30 runs per (cell, instance), pool
stratum = 60 random held-out rows. Each caption below still says what its own numbers are computed on. The paper text
decides the final wording; these are the facts a caption must carry.

**Fig 1.** One German Credit x GBT instance (test row 207), picked by a rule fixed before looking: the median-q3
instance (ties broken by row index) of the 60 pool instances at the library-default budget (2d+2048 = 2088 coalitions,
d = 20). Bars = the reference attribution (exact where enumerable, otherwise the mean of two 65,536-coalition runs);
dots = 30 runs, filled when the run's top-3 set equals the reference's. (a) the library as deployed (row D, `l1_reg` at
its default; q3 = 0.00, 30/30 runs match); (b) E2 at the same number of evaluations (q3 = 0.07, 29/30 match); (c) ECDF of
per-instance q3 over the 60 pool instances, the instance marked. The marked instance is not unusual: 70% of the pool
instances have q3 at or below its row-D value (q3 = 0, shared by many instances) and 28% at or below its E2 value.

**Fig 2.** Mean P(top-3 sets differ) against evaluations of f. Solid = R1 (two runs of the same estimator differ),
dashed = R2 (a run differs from the reference). Band = bootstrap 95% CI over the 60 pool instances of each cell. Row P
(E1: `l1_reg=False`; E2: unbiased paired). Dotted vertical: the library-default budget (d >= 12) or the enumeration cap
2^d - 2 (d = 8, Pima). Grey lines: 0.05, 0.10. All 12 cells (4 datasets x LR/GBT/MLP) have n = 60. k = 1 is the same
figure for the top-1 read-out (appendix).

**Fig 3.** (a) Evaluations at which mean q3 first reaches 0.05 (E1; interpolated; from `budget_to_criterion.csv`); one
point per (dataset, model); open triangles: not reached in the grid. The within-dataset d-sweep (German, d = 8, 12) was
only partly run (d = 8 cells with 6-24 pool instances, no d = 12 cell), so it is not drawn: d is confounded with dataset,
model and data size, and the panel is supporting evidence only. (b) q3 per instance against reference gap / noise (SE) in
log bins, bootstrap CI; gap/SE is clipped at 0.02 (exact ties at the left edge). (c) Survival function of per-instance q3
at the library-default budget, d >= 12 cells; solid row P, dashed row D (E1d). (d) Share of flips (run vs reference) in
which the swapped attributes are within 5% (solid) or 10% (dashed) of max|phi| of each other, against budget, with CI.

**Fig 4.** Not drawn: the yardstick jobs (retraining, bootstrap, background resampling) have not run, so
`yardstick_summary.csv` and `yardstick_ratio.csv` do not exist. H3 is not decided in this paper version.

**Fig 5.** (a) Reliability diagram of the predicted top-3 flip probability from one run (gap/SE) and its comparators
against the observed flip probability of the other 29 runs (leave-one-out), 8 quantile bins; held out by dataset.
(b) Brier score and AUC with 95% CI (61,560 rows in 360 clusters, bootstrap as in `diagnostic_summary.csv`). (c) q3 at
equal mean evaluations: dashed = fixed budget (mean over the cells in `stopping.csv`), solid with error bars = the
stopping rule, labelled by threshold z*. (d) Evaluations spent by the stopping rule: median and 10-90% range per z*.
Measured: gap/SE minus the best comparator is +0.054 AUC (CI 0.045 to 0.063), -0.0012 Brier (CI -0.0041 to 0.0015, a tie)
and -0.0023 Spearman (CI -0.018 to 0.014, a tie); SE alone is the strongest comparator on Brier and Spearman. So the claim
"gap/SE beats the comparators" holds for AUC only. E1's SE is our bootstrap construction (conservative, about 2-2.6x the
run-to-run SD); E2's is calibrated.

**Table 2.** Library-default budget (2d+2048 coalitions), d >= 12 datasets (9 cells, 60 pool instances each). Row P: E1
with `l1_reg=False`; row D: the library as deployed (`l1_reg="num_features(10)"`). Delta = mean relative L2 between two
runs; R1 = P(top-3 sets of two runs differ) with 95% CI over instances, bold when the cell meets the criterion (mean <=
0.05 and CI upper end <= 0.10); R2 = share of runs whose top-3 differs from the reference. `n` = pool instances. H1a =
mean relative L2 < 0.1, rejected if >= 0.1 in at least half the cells; H1b = the default cell is not reliable, rejected if
every d >= 12 cell is reliable at k = 3 and k = 1. Verdict counts are analysis's `verdicts.csv` (E1 6/9 reliable at k = 3,
E1d 4/9, E2 0/9). d <= 11 datasets are omitted (the default enumerates them fully).

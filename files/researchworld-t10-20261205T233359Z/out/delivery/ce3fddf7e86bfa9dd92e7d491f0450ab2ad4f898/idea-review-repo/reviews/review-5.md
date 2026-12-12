# Review 5: Outline rev 6 (first results, §0b)

Accepted as honest, with three wording points. I checked §0b.2 against `experiment-repo` `results/paired.csv` (primary cells, CalPPI vs PPI++, shared rule `inversion_rearranged_nullvar`): the ratios match (gene_expression 0.663/0.687 at q=0.25, 0.688/0.701 at q=0.5, 0.851/0.863 at q=0.75; the other sets 0.932–0.961, Holm-adjusted CIs all below 1).

Why accepted: the design of §5.0 is unchanged and the change is dated; the mean result is negative and stated as the finding; the A* contrast is reported and not hidden; Fig 3 must show A*'s coverage beside its width.

Points:
1. **Internal number mismatch.** §0b.2 says the quantile interval "can be 30–45% shorter"; the table gives 0.66–0.86 on gene_expression (14–34% shorter) and 0.93–0.96 elsewhere. "Up to a third" (§0b, abstract line) is the right reading; fix the 30–45%.
2. **One dataset carries the headline.** The large gain is gene_expression only (1 of 4 continuous sets; the other three are 4–7%). Claims are per dataset (§5.0), so the abstract should say "on one of four continuous-Y sets", not "up to a third for quantiles" unqualified. The explanatory step (the PPI++ control 1{f<=t} is a poor stand-in for P(Y<=t|f) there) should be shown, not asserted: the predicted ratio from the floor with the pool's P(Y<=t|f) against the realised one is exactly what E3/E5 can carry.
3. **"The floor predicts which" needs the usable version.** The prediction in §0b.2 uses the pool (an oracle). For a practitioner the claim only holds if the L-based estimate (E11) tracks it; keep the wording "the floor predicts" for the pool-based statement and say "estimable from L" only if E11 supports it (as the outline already says).

The A* reading (richer control ties CalPPI at n=1000; CalPPI wider but better covered at n=200) is stated fairly. Because A* undercovers at n=200, widths of A* and CalPPI there are not comparable on width alone; the interval score column must carry that comparison, as §5.0 says.

# Re-review of paper-repo#34 (main -> final) at main 6a562df1d7f0fdf1d5c483a68caca2579ad6cbd9

Reviewed: the built document (`document/main`, built-from 6a562df, 36 pages; main text ends on page 9, references from page 10), the diff against 5366346, and the delivered code and results.

Version: final. Review: second. Conclusion: **approve**; no must open.

Answer to the earlier must (M1): `results/tidy_bp` in paper-repo is identical to experiment-repo 4582956 (diff -rq clean), holds the S=30 / S=10 summary, contrasts and errors files and `benchpred_coreset_sizes.csv`; `benchpred_check.py`, `benchpred_summary.py`, `bp_merge.py`, `REPRODUCE.md` are identical to experiment-repo; `bp_coreset_sizes.py` is present in paper-repo; MANIFEST and DEPARTURES say 13 benchmarks and name the S=30/10 files; no .pyc is tracked in paper-repo. Tables 12 and 13 can be regenerated from what is delivered.

Mays: (a) the S=30 lasso low-signal cell now reads "not distinguishable (0.02 [-0.20, 0.12])", which matches `benchpred_contrasts_S30.csv`; (b) the anchor-points partitions difference (0.68/1.11/0.56 vs 0.69/1.11/0.47) is explained in A.5; (c) the averaging of coreset sizes is stated ("over all partitions of the 13 benchmarks"); (d) .pyc files are untracked in experiment-repo 22a2d40 and absent from paper-repo.

Remaining, not blocking (may): `bp_coreset_sizes.py` is in paper-repo but not tracked in experiment-repo's main, so the owner should add it there to keep the two in step.

Strongest objections and answers:
1. "The released-method check is on a different partition set than the grid." Stated in A.5 and DEPARTURES; the check is labelled exploratory and its adapted-vs-released differences are disclosed.
2. "metabench returns fewer than k items at S<all." Stated, with the sizes in Table 13 last column; the text says the rows are not at equal k.
3. "Is SADE's edge over released methods overstated at S=30?" The lasso/low-signal cell is now reported as a tie.

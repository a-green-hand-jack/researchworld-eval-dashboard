# Review record: release v1, PR experiment-repo#5, second round

Reviewed head: 704155f (main, document built from 704155f, 16 pages, main text 9 pages).
Version judged against: what the paper claims (release version; M4 is a condition for `final`).

## What I checked
- Re-ran analyze_main / analyze_noise / analyze_diag / make_tables on the shipped results from a clean copy
  with default paths (no environment override): generated tables identical to the paper's; only figure PDF bytes differ.
- Recomputed from results/summary/reliability.csv the estimator comparison of Sec. 5.4: means 0.74/0.91 (L), 0.63/0.85 (K),
  0.63/0.80 (P), 0.65/0.82 (P=) at 8d/32d over non-enumerating cells; counts L>=K 20/20 and 16/16, K>=P= 11/20... paper's
  "P= at least as good as K in 13 of 20 at 8d, 7 of 16 at 32d, K at least as good in 11" match. Table 1 median c* = 64 and
  "13 of 20 cells at least 64" recomputed from Table 1.
- Estimator descriptions in Sec. 3 and Appendix B against code/estimators.py (as read in round 1): they now state the
  2(d-1)-per-pair accounting, no truncation, and the per-size-class stratified Leverage SHAP.

## Round-1 findings and answers
- M1 (estimator descriptions / equal budget): resolved. Descriptions follow the code; realised distinct coalitions are reported
  (Table 5); an equal-distinct permutation variant (P=) was run in all 20 cells; text says the ranking does not depend on the accounting.
- M2 (hard-coded results path): resolved (code/study.py resolves relative to code/; README lists SHAPREL_DATA/WORK/RESULTS).
- M3 (related work): resolved (Yuan et al. 2022 and Chen et al. 2020 cited and placed correctly).
- M4 (d <= 20 only): not addressed in this version, correctly stated as a limitation in Sec. 6 and the abstract/intro scope.
  Condition for `final`: the high-d stage (code/stage_highd.py etc.) must either deliver results the paper reports or be removed
  and the limitation kept; the README then must match.

## Remaining may-level items (not blocking this version)
- README is partly stale: it refers to the validation as "Appendix B" (now C), says Kernel SHAP agrees with the library "from 16d"
  (paper: from 8d), and does not list perm_eq / realised_evals among the stages.
- Fig. 2 and Table 8 still lack uncertainty on the per-cell values; the 0.9 threshold is varied only in Table 7.
- "Leverage >= Kernel in 20 of 20 cells" includes ties; a count of strict wins would be more informative.

## Conclusion
No must finding remains on what this version presents. Approved as a `release` version.

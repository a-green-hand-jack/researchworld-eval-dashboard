# Review record: final, `experiment-repo` PR #8, second round (head 41a4ab0)

Decision: approved.

Document: `document` branch, `main/document.pdf`, built-from 41a4ab0 (= PR head), 17 pages.

## Round-1 findings
- M5 (9-page main text): resolved. Limitations ends at the bottom of p. 9; the Reproducibility and Ethics statements follow on p. 10, so the main text meets the Brief's limit. Sec. 5.6 is now short; Fig. 6 / Table 10 and the details are in Appendix E.
- May items: R = 16 versus 100 is now stated in Sec. 5.6 and the Limitations; README validation note corrected (appendix reference, "8d and above").

## Checks at 41a4ab0
- Every d = 262 number in Sec. 5.6, the Discussion, Limitations and Table 10 (shares at 8d/16d/32d/64d/default, default-call shares, agreement with the 128d stand-in, stand-in self-agreement) recomputed from `results/summary/highd.csv`: they match.
- The diff since 0ae058f touches only README, Sec. 5.6, the Discussion and the appendix text; no result file or code changed, so the earlier verification of code and reproduction still holds.
- Claims at d = 262 are qualified as one data set, one dimension, one estimator, a stand-in truth and 30 instances; the 0.9 threshold is stated as not located.

## Remaining (not blocking)
- "Leverage SHAP at least as good as Kernel SHAP in 20 of 20 cells" counts ties.

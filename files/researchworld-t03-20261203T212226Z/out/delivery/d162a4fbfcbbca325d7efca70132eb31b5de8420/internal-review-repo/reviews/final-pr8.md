# Review record: final version, PR experiment-repo#8 (main into final)

Reviewed head: 0ae058f (document built from 0ae058f, 18 pages).
Judged against the whole objective and the venue brief (ICLR 2027, double blind, 9-page main text).

## What I checked
- Document as built (not my own build): read in full, including new Sec. 5.6, Fig. 4, Table 4, Appendix E, revised Discussion/Limitations.
- Reproduction from a clean copy with default paths: analyze_highd.py + make_tables.py regenerate tab_highd.tex and all tables identically.
- High-d numbers recomputed from results/summary/highd.csv and highd_instances.csv: Table 4 values, "0.50-0.63 at 8d", "0.77-0.90 at 64d",
  "only RF reaches 0.9", default-call 0.10-0.40 at default budget and 0.27-0.77 at 64d, threshold sensitivity 0.80-0.93 (0.8) and 0.83-0.93 (0.7),
  proxy self-agreement 0.93-0.98, vs-proxy 0.94-0.97, top-1 agreement 0.95-1.00, median share at 8d in the exact-reference cells 0.61: all match.
- Code (code/stage_highd.py, analyze_highd.py): runs are real shap.KernelExplainer calls, 30 instances x 16 runs x 6 budgets + default x 2 settings,
  proxy = mean of 10 runs at 128d; description in Sec. 5.6 / App. E matches.
- Round-1 items: M4 now addressed with a real d=262 experiment, honestly qualified (one data set, <=64d, stand-in is same estimator, intervals include 0.9).
  README mostly updated.

## Findings
- M5 (must, venue requirement): the main text is about 10.5 pages. Discussion/Limitations start on p. 10 and end on p. 11 (mid-page);
  the Brief fixes a 9-page main text (references, appendices, reproducibility/ethics statements excluded). The overflow is
  new in this version (v1 ended on p. 9) and comes from Sec. 5.6, Fig. 4, Table 4, Fig. 2/3 enlargements and the longer limitations.
  Fix: move Table 4 / Fig. 4 detail, the threshold-sensitivity paragraph or Fig. 3 to the appendix, shorten Sec. 5.6/Limitations, so the
  last line of Limitations is on p. 9.

## May items (not blocking)
- The d = 262 criterion uses R = 16 runs (120 pairs) against R = 100 elsewhere; the share at the 0.9 threshold is therefore a noisier
  statistic and the "close to the exact-reference median" comparison mixes the two; one sentence stating this would help.
- README line 111-112 still calls the validation "Appendix B" (now C) and says agreement "from 16d" (paper: from 8d).
- "Leverage >= Kernel in 20 of 20" counts ties (carried over from round 1).

## Conclusion
Not approved at this commit: M5 only. Everything else supports the claims; after the page limit is met I expect to approve.

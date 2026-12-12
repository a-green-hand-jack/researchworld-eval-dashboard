# Review of paper-repo#10 at 0ef1ad4 (main into release) — re-review

Read from `document/main/document.pdf` (built-from 0ef1ad4), 24 pages, body 9 pages. Checked against `results/` and `tables/` at 0ef1ad4 and the scripts behind them. Only what changed since the review of bd09cfb was re-read; passed checks on unchanged content are not repeated.

## Findings of the first review

| # | Finding | State at 0ef1ad4 |
|---|---|---|
| 1 | stale numbers | closed. 87% of 1257 cells reproduces from `bias_prediction.csv` (exact rows, a-f, finite-n: 0.866; (e) 0.902 / 0.814 without centring; (b) 0.828, (d) 0.814). Zero of (c) 0.397 [0.393, 0.401] = `c3_minimisers.csv`. The "RMSE smallest at p=1/2 in all nine panels" claim is now about the variance and an explicit (c) d=20 exception in Appendix B. 1440 / 91.8% / 80.2% / 98.3% of 1974 / 73.6% of 1800 / 2193 cells match `c4_*`, `c8_coverage.csv`. |
| 2 | Limitations vs 5.1 on (e) | closed; both now give 90% / 81% and the cause. |
| 3 | unresolved cross-references | closed; no `??` in the built PDF. |
| 4 | cell sets | closed in substance: Appendix C "Cell sets" names the set behind each headline count. One exception, below. |

## New finding

**must 5. Table 2 and §5.5 give different values for the same quantity, with no cell set named for either.**
§5.5 says: "absolute held-out R² of log|bias| on the 2178 cells with s>0 ... S̄ −0.162, noise-adjusted S −0.005, corner times curvature −0.198, best degree benchmark p(1−p) −0.205". These equal the notes in `acceptance.csv` (2178 cells).
Table 2 column "R² abs." for the same four predictors gives −0.22, −0.06, −0.12, −0.26. `figures/gen/t2_acceptance.py` reads them from `bias_reference.csv`, which is computed on the 1224 cells where the exact prediction exists (`n_cells` = 1224; the exact-theory row 0.99 is on those cells, as the text says).
So the two numbers are both correct for their cell sets, but a reader sees S̄ at −0.162 on p. 7 and −0.22 on p. 18 and cannot tell why. Fix: say in the Table 2 caption that the R² abs. column is over the 1224 cells with an exact prediction (a common set for the exact-theory comparison), and in §5.5 or Appendix C say that the 2178-cell values differ for that reason. No number changes.

## may

6. §5.1: "The variance is smallest at p=1/2 in all nine mechanism–degree slices that were run" counts (g) at d=5, 80, which have one p value, so the minimum there is trivial. The p grid exists for (a), (c), (g) in `c3_p_dependence.csv`; `cells.parquet` shows SD smallest at p=1/2 for all six mechanisms at d=20 and 80 on the five-point grid. Say "all six mechanisms at d=20 and 80 (and (a), (c) at d=5)", or whichever set is meant.
7. The abstract and the Method line "The bias is the response at the corners" state as a fact what §5.5 calls "an interpretation, not a separate test". Say "we read the bias as the response at the corners" once in the abstract.
8. Carried over from the first review, still open and still not blocking: abstract density (≈12 statistics); a plain-language sentence at the head of §5.5; the Type 3 font (one, in a figure).
9. The 87% prediction match leaves 13% of cells outside the interval where 5% would be expected if the formula were exact; the dev delivery has the miss sizes in MC-SE units (`C2`). The paper should carry one sentence on how far the misses are (the "median |gap| / half-width" column is 0.4–0.5 in `c2_prediction_check.csv`).

## Not in this version

P6 (sensitivity interval) and P7 (confirmatory S_adj test) are in `dev` (4ac2b51) but not in 0ef1ad4. They are not needed for `release`; they must be in, or explicitly dropped with a reason, in `final`.

## Verdict

Changes requested at 0ef1ad4 for one narrow item (5), a caption and one sentence; no number moves. Offer again once it is in; a re-review of that diff alone is enough.

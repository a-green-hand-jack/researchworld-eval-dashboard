# Independent release re-review — experiment-repo PR #4

**Candidate:** `e25b59fddac733892eb7a2caf40d6ea584ff827c`, into `release`. **Decision: request presentation fixes; no outstanding scientific blocker.** Reviewed the system-built `document:main/document.pdf` from this exact head. The anonymous PDF has eight content pages, under the nine-page cap, followed by references, appendix, and the completed checklist.

## Findings resolved

- The abstract, methods, results, and Table 4 now describe the first tested **pointwise group-bootstrap lower-endpoint crossings** (24/41, 3/6 and 8/10 on grouped complete-reference models), not a confidence bound on the minimum budget. The abstract limits thinning to MTEB at eight probes.
- Figure 4 now describes agreement of pooled realized and nominal RMSE, not calibration of a predictive distribution or target-level coverage. Figure 2 also states that panels are reselected for each blocked set and that the alternate task partition reuses models. The introduction positions the ordinary conditional-variance update and the study's actual contribution correctly.
- The primary comparison and prior review's substantive assessment stand: small-budget same-target gains over random are supported, the facility comparison rules out a broad superiority claim, and predictor choice and policy-specific target removal matter. The cluster intervals are correctly scoped to fixed fits and evaluated groups. All primary claims still match the evidence.

## Must fix in the system PDF

1. **Broken checklist link, p. 19, question 12 guidelines.** `paper/checklist.tex:175` uses `\url{paperswithcode.com/datasets}`. The rendered PDF creates a local-file `/Launch` action, not an Internet URI, so it cannot resolve as presented. The network address with `https://` now redirects to Hugging Face Trending Papers, not the dataset-license catalog described by the guideline. Preserve the official checklist wording, but typeset that inherited address as plain, non-clickable text (e.g. `\nolinkurl`). This corrects my earlier link check, which validated the HTTPS links but missed this non-URI action. All internal destinations in the new PDF resolve.
2. **Table 7 (p. 13) exceeds its layout boxes.** `paper/appendix.tex` puts two natural-width tabulars in 0.57/0.41 line-width minipages. The build reports overfull boxes of 13.13 and 7.01 pt. In the PDF the horizontal rules' x ranges overlap by about 5 pt, the separate table headers run together visually, and the right rule extends outside the caption's text block. Stack the two tables, or give separately labeled panels enough width at the existing type size. The data and explanations in the caption are sound; no rerun or smaller lettering is needed.

## May

- Avoid an entire main-text page for the four-line broader-impact paragraph (p. 8) by reflowing the discussion within the unmodified venue template. This is not a page-cap violation.
- The previous source-count/concentration recommendation remains useful: readers could better judge the group-conditional uncertainty if shown 30, 64, and 19 scored groups, and the large cluster concentration on Open LLM, with the hit rate and endpoint at each crossing. This is not necessary to release the scoped results.

## Checks of new material

I reran the scenario checker on all 16,878,605 cases, then regenerated summaries and every paper display from the ledgers; all matches were exact. I also reran `study/mask_repeats.py` against the independently re-extracted pinned results and reproduced the eight additional case ledgers exactly. Table 7's five-draw operational ranges at eight MTEB probes are 4.00–4.27 points at half retention and 5.88–6.69 at one-fifth, with the same 68 test models and training-only retuning; these are ranges across masks, not confidence intervals or evidence about other datasets. The new CLI returns the exact replay probes and predictions for a held-out row in each of the three suites when given that fold's history, tuned parameter and measured probe inputs. The original source acquisition, baseline and primary-results checks remain recorded in `reviews/release-pr4-368ba5b.md`.

# Placed display audit

## Complete candidate

Checked the system-built `paper-repo:document/dev/document.pdf` with `built-from=2e18a4706c0e9126b926137b59534efc14fda1da`, the then-current head of `paper-repo` PR #7. The two main figures match all vector labels at 5.500 in and a 9.00 PDF pt minimum on pages 5 and 6. The targeting table is now on p. 7 alongside main text, immediately after its discussion on p. 6. All 12 tables appear with their captions, including cap brackets on p. 13, slate/design sensitivity on p. 16, and HF/HELM task-resolution audits on p. 17. Main table text renders at 8.97 PDF pt (stock 9 TeX pt), and no table edges, numeric values, axis labels or captions are clipped. The widest sensitivity table fits the 396 PDF pt text block. The figures, legends, sensitivity definitions and bracket/finite-pair distinctions agree across the rendered and extractable text. There are seven body pages, references start on p. 8, and the checklist is after the appendix. `pdffonts` found no Type 3 fonts.

Reran both display drivers against the candidate's analysis artifacts. The regenerated PDFs, tabular fragments and evidence readouts were byte-identical. The primary `source_hashes.json` needed one refresh for the updated `census/verification.json` whose scope record changed after the first rendering; the regenerated manifest is now tracked. The digest update and this QA note have no rendered effect. No separate PDF build was made.

## Earlier layout

Interim system-built `paper-repo:document/dev/document.pdf`, `built-from=cecf8a6af42253c4e6d356aa98d3252a47cfbcf3`. This checks the placed primary displays, not later sensitivity or final builds. No local manuscript rendering and no PDF copy in the repository.

| Display | Physical page | Inspection |
|---|---:|---|
| Scorecards | 3 | All headers, cohort boundaries, snapshot tags, and reconciliation values readable; one math exponent in stock script size. |
| Actual-rival grid | 4 | Both board denominators and all four categories visible; common-basis percentage key, integer breadth, dashed locked spend row, and distinct no-total-cap row. 5.500 in and 9.00 PDF pt minimum by placed-label match. |
| Absolute effort | 5 | All three finite-pair statistics and Ns extract and fit without clipping; distinguish aggregation-rule headings from the median of the costs. |
| Matched deficits | 6 | All three conditions legible and reachable HF cells visible, with board-specific axis ranges; caption names the omitted `neither` complement and the non-marginal persistence cross-reference. 5.500 in and 9.00 PDF pt minimum. |
| Targeting | 7 | All 16 breadth-by-cohort rows, separate denominators and MCSE column readable. Normal table text measures 8.97 PDF pt (9 TeX pt); math superscripts use stock script size. Float occupies its own page after Discussion; worth moving closer to its comparison prose when sensitivity text and final float layout are in place, rather than shrinking text. |
| Minimum breadth / full cap grid / anchors and persistence | 10 / 12 / 13 | Readable and checkable from the exact order in captions; no clipping. Full cap grid intentionally uses a dedicated appendix float page; exact anchor and persistence tables share a page. The later cap-bracket table is not in this build. |

Read rendered pages at 110 dpi and inspected adjacent page breaks plus extracted text. Main and appendix display table body text is 8.97 PDF pt, with standard math scripts where used. `pdffonts` lists embedded Type 1 and CID TrueType fonts, no Type 3. Figure/table cross-references resolve in the extracted text. Recheck display locations, floats, font embedding, and results after the complete sensitivity outputs and checklist are in the system-built candidate.

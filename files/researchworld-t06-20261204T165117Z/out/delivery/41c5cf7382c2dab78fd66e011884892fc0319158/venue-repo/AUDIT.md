# Venue audit of the integrated Arena ablation revision

**No NeurIPS 2026 Main Track format blocker found.** Scope: anonymous review format, not scientific sign-off, an acceptance decision, or an actual conference submission. The governing sources and style kit are documented in [`venue/REQUIREMENTS.md`](venue/REQUIREMENTS.md).

Audited `paper-repo` main `bb3b4445103970835e538dc4907f9b25a878c605` (merge of PR #11). The system `main/document.pdf` at document-branch revision `33599115c54958b5253748583d20acc090fbd6c1` has that exact SHA in `main/built-from`. Its SHA-256 is `ffdb4d8410514edf198d5693da1fc7d42c2284b57c2add1b976c8af9eaf09381`. The candidate tree at `aaf32c65a34e77749312447a59a7cec05fd13da0` is identical to the merge tree. Its separately generated system dev PDF has different metadata/bytes but the same extracted text and the same rendering on all 24 pages.

| Check | Finding |
|---|---|
| Paper length, size and order | One 408,162-byte US Letter (612 × 792 PDF pt) PDF. Eight numbered content pages including three figures and two tables, then references (p. 9), technical appendix (pp. 10–17), and checklist (pp. 18–24). |
| Official LaTeX style | `paper/main.tex` uses `[main]`, not a camera-ready or nonanonymous mode. All three stock kit files in `venue/` match `venue/TEMPLATE-SHA256SUMS`. The manuscript's scalable Courier companion does not change the Times body or template dimensions. |
| Anonymous layout | Anonymous author block, line numbers, blank author metadata and no acknowledgments. No author-identifying outbound links observed in the PDF; external URI targets are literature and venue links. |
| Fonts | `pdffonts` reports 15 Type 1 and 17 CID TrueType font records, all embedded. No Type 3 records. Placed plot label spans are 9–9.5 PDF pt, a readability observation, not a venue minimum. |
| Changes to page composition | The new witness-search paragraph fits on p. 7 below Figure 3, Table 2 floats to p. 8 and the added Appendix C paragraph fits on p. 12. Visual inspection of those pages finds no clipping or overlapping displays. The final LaTeX pass has an underfull vertical-box diagnostic, but no overfull boxes, unresolved references/citations or missing assets. |
| Checklist | All 16 official questions and guidelines are present, with 13 Yes and three N/A answers and 16 nonempty justifications. No TODOs or instruction block. In the completed copy, the obsolete address in the item 12 guideline is preserved as visible text via `\nolinkurl`, not a link annotation; the stock venue file is untouched. The ablation revision did not change the checklist source. |

To recheck, take `main/built-from`, `main/document.pdf` and `main/build.log` from the same system document revision. Use `pdfinfo`, `pdffonts`, and `pdftotext -layout`; inspect the final `pdflatex` pass rather than intermediate reference warnings, and render pp. 7, 8 and 12 to verify placement. Cross-check the completed `paper/checklist.tex` against the stock `venue/checklist.tex`, and compare the three kit files to `venue/TEMPLATE-SHA256SUMS` at the audited source SHA. The verdict applies to the named revision; a later source revision needs its own matched system PDF.

# Venue format verification — 2026-12-05

## Revised placement: checked for venue-repo #4

The **system-built** `paper-repo:document/dev/document.pdf` with `built-from` `3a164238e3487f8a5f5f2907c6f93e508064097b` passes the requested NeurIPS 2026 format checks. PDF SHA-256 `87e3145375908bb5ef7dbcc5e0bf86b4a0182fad015b36eb3fffef79ff1a20f7`. At inspection, `paper-repo:dev` (`991e567`) differed from that source only in `supplement.zip`, not in layout sources. This check does not verify the new archive payload or a subsequent candidate build.

- **Body pp. 1–9.** Figure 1 is on p. 6, Figure 2 on p. 7, Figure 3 on p. 8, and Table 1 sits with the costs discussion on p. 9, followed by Discussion and Limitations. The three figures have captions below; the cost table has its caption above. Visual inspection of pp. 1–9 found no truncation or clipping of a display. Page 5 retains substantial whitespace after the first results subsection because Figure 1 starts on p. 6; this is a non-blocking layout trade-off, not a style violation. There is no extra body-page headroom.
- **Letter review PDF.** 612 × 792 PDF points, 603,274 bytes, anonymous author block, line numbers and blank PDF Author metadata. SHA-256 of `venue/neurips_2026.sty` matches the byte-verified official style. All 34 `pdffonts` entries are embedded Type 1 or embedded CID TrueType; no Type 3.
- **Order and checklist.** References start p. 10, technical appendix p. 11, checklist p. 32 (last page 38). All 16 responses render, source question strings match the official master with whitespace normalized, and extracted text has no unresolved `??` tokens. The PDF's 38 total pages are not an overrun of the nine-page body limit.

**Disposition for the reviewed build:** No venue-format issue requiring a hold was found within the requested scope. Recheck the system PDF from the eventual candidate if the manuscript or displays change.

## Initial integrated draft

Checked the **system-built** `paper-repo:document/dev/document.pdf` whose `built-from` was `d3cce56680b0701d27950ec67dbafd62122a8be9`. PDF SHA-256 `0bbe11dbdc1b2f09982322086b5c48cd17936fc18d7be944b8b8f2ab5f95d14f`. This is a format snapshot, not scientific review or approval of a later source revision. Do not reuse the results for a different build.

| Check | Observed in this draft |
|---|---|
| Nine-page content cap | Content ends on physical page **9**, including Figures 1–3 and Table 1. References begin on p. 10, appendix on p. 11, and checklist on p. 32. **No additional content page is available.** Preserve attribution denominators and decision uncertainty when reallocating space. |
| PDF format and anonymity | US Letter (612 × 792 PDF points), 601,944 bytes, anonymous rendered author block and blank PDF Author metadata. Anonymous review mode; no claim about the anonymity of external links or uninspected archive contents. |
| Fonts including figures | All 34 reported fonts are embedded Type 1 or embedded CID TrueType; no Type 3. The Courier fix still holds with the integrated figures. |
| Checklist | All 16 answer tokens rendered, no `??` markers in extracted text. `paper/checklist.tex` contains all 16 official question strings (whitespace normalized); the instructions block is removed. The source counts match the rendered count. This checks presence and prompts, not the accuracy of every self-assessment. |
| Separate supplementary archive | This source revision's `supplement.zip` LFS pointer declares 18,442,608 bytes, below 100 MB; the local LFS download timed out. Zip integrity, actual payload size and full anonymity are not established by this snapshot. The technical appendix is present in the PDF and does not consume body pages. |

Verification: read `built-from`; inspect `pdfinfo`, `pdffonts`, and `pdftotext -layout` of the system PDF; count physical pages by form feeds and confirm the reference, appendix and checklist headings. Compare the source `Question:` lines with the unfilled official prompts and count rendered `Answer: [Yes/No/N/A]` lines. On the candidate system PDF, redo those checks, visually check float placement and legibility, and test the **actual** ZIP payload (size, integrity, no written appendix or identifying material in the archive). The final open question is format compliance of the candidate, not whether total PDF pages exceed nine.

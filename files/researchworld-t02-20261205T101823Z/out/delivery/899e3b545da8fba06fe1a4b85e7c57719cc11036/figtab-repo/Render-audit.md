# Display acceptance checks

- Reproduced all 23 PDF/TeX assets byte-for-byte with the released
  `figures.code.render` and `figures.code.appendix` commands against the final
  confirmation tables. The generators validate arm keys, endpoint cohorts,
  exact censor counts, pairing/sign, and checkpoint count/loss inputs before
  plotting. The 10 helper tests passed.
- All seven standalone PDFs are 396 PDF points wide (ICLR full text width).
  Matplotlib embeds vector lettering. The smallest extractable lettering is
  9.03 TeX pt at 1:1 placement; the agreed plot floor is 8 TeX pt. Inspecting
  rasterizations of the standalone assets caught and corrected a long heading,
  crowded loss-label units, and a legend over the permuted loss curves.
- Checked the system-built `paper-repo` `document` branch, `dev/document.pdf`
  with `built-from` `920ea8a443353d8be39e979fb91eee23ea5d3c4e` (not a local
  build). All 278 label spans from the seven placed figures were extractable
  at 9.03 TeX pt or larger; all fit inside the page's 108–504 PDF pt text block.
  The included table bodies use 9.00 TeX pt, without downscaling. Reviewed
  the numbered figure/table pages at reading scale and cross-checked the
  rendered text. Figure 1 occupies a float-only main-text page in this layout;
  it was not clipped or separated from its caption. No unresolved display
  references found in the extracted text.
- The build above includes the main clock and diagnostic figures and the
  11 placed tables. `scope.tex`, `scope-changes.tex`, `rare-clock-bounds.tex`,
  `permutation-gates.tex`, and `hybrid-readout-gaps.tex` were not placed in
  that draft; their source rows were checked but this audit does not certify
  their eventual placement. Recheck changed pages on the candidate build.
- Later system build `4749220ae63a5c9e5a27b468b2e2ac46095d7e5a` places the
  scope table on main-text page 9 at 9.00 TeX pt. All scope columns, including
  low/high event counts and the 60%-density 0/0 row, are on the page with the
  qualification in the surrounding text. The supplementary scope comparisons,
  no-event bound and permutation gate also render legibly; the last of these
  currently uses a float-only appendix page. The AI statement and references
  start on page 10. The subsequent readout-figure source update annotates the
  pointwise bands within the native-width art, without changing asset height.
- Replayed all 24 assets from the final four-arm export in manuscript commit
  `1697786dd0d201010797a479fc0c51e55ae9b3e1`; every file matched byte-for-byte.
  The new interaction table's paired denominators, all-four-crossing counts,
  and signs match the audited block export, and the annotated readout PDF
  still has 9.03 TeX pt minimum text at its original 396 pt width.

## Integration candidate: PR #7

Reviewed the system `dev/document.pdf` whose `built-from` exactly matched PR
head `5603648e262dccf7481bccafcb82454b0bd72d07`. Its figure and table sources
are unchanged from the byte-for-byte replay above.

- All seven figures match their source PDFs' extracted text span-for-span
  (279 spans); smallest text 9.03 TeX pt, inside the 108–504 PDF pt text
  block. Figures 1–3 now share pages 5–7 with narrative; no float-only main
  page remains. Figure 3 identifies the pointwise intervals in art and caption.
- Visually checked all 16 placed tables and verified body text at 9.00 TeX pt.
  No clipped displays or unresolved display references. The main text ends
  on page 8, the AI statement and references start on page 9, and the
  supplement ends on page 19.
- Table 13 (p. 18) presents 0/0 verified held-out crossings for the
  lower-density frozen width contrast. The p. 8 text explains that the
  restricted clock assigns the same cutoff to those non-crossings, and
  Table 15 gives the separate no-event bound. Neither result establishes
  equal eventual timing. The descriptive matched hybrid interaction appears
  in the main text (p. 6), with its editable table supplied but unplaced.

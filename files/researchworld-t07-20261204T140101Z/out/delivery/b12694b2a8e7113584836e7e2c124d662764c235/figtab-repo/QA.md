# Measured display QA

## Integrated preflight on paper `dev` at `ced9766d455227ab8f9a67e38c3b954ffd8bd8e4`

Read the system `document` branch's `dev/document.pdf` and checked `dev/built-from`, not a local TeX build. The 47-page Letter PDF (418,841 bytes) starts AI disclosure on p. 7; main Figures 1–2 and Tables 1–2 are on pp. 4–6, inside the eight-page body limit. The final LaTeX pass has no overfull box, oversized float or unresolved reference reported. Metadata author is `Anonymous Authors`; `pdffonts` reported no Type 3 fonts.

- Figures 1–9 are rendered as 486-PDF-point-wide vector forms placed at `\textwidth`, with minimum nonblank figure text of 9.465 PDF pt measured for **each** figure's content clip. Figure 3 is the fold-level same-core evidence (p. 41); Figures 4–9 are the budget curves (pp. 43–47). Visual checks of the supplementary layouts included the packed two-figure HELM page; no clipping or legend overlap observed.
- Main Table 1 (p. 4) and Table 2 (p. 6) content clips have minimum 8.966 PDF pt, i.e. 9 TeX pt. The appendix tables use the same `\small` native type; the appendix did not require scaling or a reduced type macro. Scope, support and the distinction between exact gap-variance effects and draw-based ordering are visible in the captions and companion tables.
- Independently verified 25 distinct SHA-256 input/output hashes recorded for 12 displays in `figures/regeneration.json` against the measured `reproduction/summary/` inputs and generated outputs. The main text figures use the original locked primary estimands. The supplement adds diagnostics and does not replace the main comparator or headline effects.

## Candidate review: paper PR #6, `79b273702527b343fa1f4a964495a601c18f973d`

The first candidate omitted the already delivered fold-level risk and budget appendix; the updated candidate includes them. The system's `dev/built-from` exactly matched this updated candidate head (no separate `pull-6` artifact was published). The exact candidate again had 47 pages, body displays on pp. 4–6, all nine figures at 9.465 PDF pt minimum with embedded Type 1 fonts, and both main table regions at 8.966 PDF pt. No final-pass overfull box, oversized float or undefined-reference warning. Independent regeneration from the locked inputs yielded byte-identical TeX for all three fragments and identical extracted text and 1.5× raster samples for all nine vector figures.

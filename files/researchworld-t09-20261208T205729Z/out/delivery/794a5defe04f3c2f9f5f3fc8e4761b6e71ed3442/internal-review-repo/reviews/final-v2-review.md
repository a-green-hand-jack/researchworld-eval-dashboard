# Review of paper-repo#6 at dd5b112 (final v2; built-from dd5b1128c7b7 matches main)

Read from the `document` branch build (21 pages: body 9, references 1, appendix, checklist). Checked against `experiment-repo` `results/summary/*.csv` and `FINDINGS.md`.

## Earlier must findings

| # | Status at dd5b112 |
|---|---|
| M1 edge-extrapolation formula undefined | Resolved: Appendix A.4 gives the formula, its assumptions, and says it is an observed bound, not derived (cell ratio <= 0.97). |
| M2 diagnostic unspecified | Resolved: A.5 gives sampling ranges (Table 4), quantities, models, flags; the extrapolation check (fit at or below median exposure, t of mean residual above) matches `sim.py`. |
| M3 hypotheses/rules not stated | Resolved: A.3 lists H1-H6 with rule, outcome and which fired; intro points to it and the two fired rules agree with FINDINGS.md. |
| M4 variance claim without conditions | Resolved: abstract, intro bullets, "Practically" paragraph and Discussion carry the conditions and the 0.63-5.0 range (Table 2). |
| M5 mechanism scope | Resolved: abstract says "response shapes (of one-hop interference)"; intro says "mechanism means shape"; limitations repeat it. |
| M6 Fig. 2 legibility | Resolved: legend outside the data, Bernoulli visible, p labelled in (c). |

## Open

**M12 (must, venue requirement): bitmap/Type 3 font.** `pdffonts` shows one Type 3 font (F53) on pages 1, 12, 17-19. It is the EC typewriter bitmap font (`ectt1000`, built by mktexpk in `build.log`) used for `\texttt` text (the email placeholder, `edge_pred_bias`, the checklist URLs). The venue record says: Type 1 or embedded TrueType only; no Type 3, no bitmap fonts. Fix: use a scalable typewriter face, e.g. `\usepackage{lmodern}` (with T1 fontenc) or `\renewcommand{\ttdefault}{lmtt}`, then check `pdffonts` shows no Type 3. This is the only must left; the text and figures are otherwise fine to approve.

May (do not hold a version):
- M7 21 references against the venue record's 35-60; still short.
- M8 abstract is number-dense.
- M10 Table 8: lasso under diversified GCR on Stanford3 (1.74) is unexplained.
- M13 Sec. 5.3 pairs "convex response at p = 0.2" with "HC1 coverage 0.16" and "0.87"; these are averages over the six curved cells per graph and design (`real_cells.csv`), while Table 8 shows 0-3% for the single convex cell. Say "averaged over the six curved cells".
- M14 Appendix A.1, A.2, A.8, A.9 are a figure or table each with no text; one sentence each saying what to read would help.

## Strongest reviewer objections and what answers them
- Simulation-only, one mechanism: scope is stated in abstract, intro, Section 6; claims are worded as conditional.
- Interval coverage is poor: the paper reports it (0.60 overall; no safe flag reaches 0.95) and says the diagnostic ranks rather than certifies.
- Pre-stated rules: now in A.3 with outcomes; fired rules disclosed.
- Real graphs are two: said, with intervals marked conditional on the graph.

## Decision
Request changes for M12 only; approve on a head that shows no Type 3 font in `pdffonts` and otherwise unchanged text.

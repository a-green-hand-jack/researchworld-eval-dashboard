# Candidate display review (`paper-repo` #8)

Reviewed exact candidate head `f51b4c0246b6929eb77410123416e21284a7a598` using the system-built `paper-repo/document:dev/document.pdf`, whose `dev/built-from` contained this same full commit. This supersedes the intermediate `dev-placement.md` check. No local manuscript build was used.

- Main Figures 1–4 occur on pages 6, 7, 7 and 8, before the AI Use/Impact statements and References. The separately placeable depth sweep is before the references. The four-class figure uses its full native width; all three panel-depth labels, both axes, and all five legend entries are legible. Close scaled/unscaled markers are not displaced; Tables 11 and 13 supply the numeric coordinates and paired contrasts.
- Appendix Figure 5 and Tables 1–22 are present. The four-class diagnostics (pp. 16–20) retain the distinction between projected region width and audit interval width, the observed decision triplets, the separate count brackets and rate CIs, and the overall versus prespecified-stratum comparison. Visually checked headers and last columns for clipping. Appendix Table 22 has its own float page and is readable.
- `displays/audit_pdf.py` on each of the five figure and 22 table body rectangles returned 9.000 TeX pt throughout; captions and inline math were not included in these body regions. All fonts were embedded Type 1 (`pdffonts`). The extracted captions and cross-references resolved, and the examined build log had no overfull warnings.
- Candidate display files match their verified delivered versions. The source and command map is `paper-repo/displays/README.md`; reproduction uses the canonical, analysis-owned inputs under `reproduction/`.

No blocking presentation issue found for this candidate.

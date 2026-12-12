# Workflow PDF format checks

These are checks of identified workflow artifacts, not release approval or an evaluation of scientific claims. Recheck after the paper or its displays change.

## `paper-repo/dev` preview built from `a9048aeae07ac2588ee7e87bf57221c1d1f523d1`

- `paper-repo` branch `document`, `dev/built-from`, identifies the source above. `dev/document.pdf` SHA-256: `e6fdec329a281990c500de1a43b29663a07e61f1694a1e3d17eab71a3c9c3295`. The integrated style's SHA-256 matches [the official manifest](template/PROVENANCE.md).
- `pdfinfo`: US Letter (612 × 792 PDF points), 309,825 bytes, 22 pages total. Physical pages 1–8 contain the main text, including F1/F2 and Tables 1–2, so the preview is within the nine-page cap. References begin on p. 9; technical appendices start on p. 10, the checklist on p. 16. Page 8 is short; there is room for revisions without changing style or shrinking the displays.
- `pdffonts`: embedded Type 1 and embedded CID TrueType only, including the imported plots. Rendered pp. 5–7 show both main graphics and tables with legible labels, panels and captions within the text block. No overfull boxes reported in the workflow build log. Earlier passes have transient undefined-reference/citation messages; no unresolved `??` tokens were found in the rendered PDF text.
- Anonymous author block; no personal name in the PDF Author field. One-paragraph abstract of approximately 160 words. The rendered checklist has 16 questions, answers and justifications, with no TODO tokens; a source comparison confirmed the official headings, questions and guidelines were retained. These are structural checks, not certification of each checklist justification or of supplement anonymity/completeness.

Measurements use the workflow PDF, with Poppler `pdfinfo`, `pdffonts`, `pdftotext -layout` and page renders from `pdftoppm`; no new LaTeX build was run.

# Venue: NeurIPS 2026 Main Track (short form; full text with sources: `REQUIREMENTS.md` in the venue-repo)

## How to include (offline build, pdflatex)
- In `paper/main.tex`: `\documentclass{article}`, `\usepackage{neurips_2026}` (no option = anonymous submission mode; never `final`), with `venue/` on the TeX path (`\input` or `TEXINPUTS=../venue//:`).
- Keep `\usepackage` of `natbib`, `booktabs`, `graphicx`, `amsmath` etc. as needed; do **not** load `fullpage`/`geometry`, do not edit `venue/neurips_2026.sty`, margins, font sizes or vertical spacing.
- End of the document, in this order: references, appendices, then `\input{checklist.tex}` (copy `venue/checklist.tex` to `paper/checklist.tex`, fill in; delete the instruction block, keep the heading "NeurIPS Paper Checklist", keep questions, answer with `\answerYes{}/\answerNo{}/\answerNA{}` and a 1-2 sentence justification each: 16 items; missing = desk reject).
- `venue/neurips_2026_instructions.tex` is the official instruction document (reference only; it compiles offline).

## Limits
- **Main text: 9 pages including figures and tables.** References, appendices, checklist, acknowledgments are not counted and have no limit. Excess = not reviewed.
- US Letter, one column, text block 5.5 x 9 in, Times 10/11 pt. Floors: `\scriptsize` 7 pt, `\footnotesize` 8 pt, `\tiny` 6 pt; references may be `\small` (9 pt).
- Figures: full width `\linewidth` = 5.5 in, half 0.48`\linewidth` (~2.6 in); figure text >= 8 pt at final size (never < 7 pt); vector PDF with embedded fonts (no Type 3: matplotlib `pdf.fonttype=42`); caption below figure, above table; `booktabs`, no vertical rules; table text 8-9 pt.
- Anonymous: no author names, no acknowledgments, no repository URL or identifying link; own earlier work in third person; code goes as an anonymised ZIP (<= 100 MB) supplement. Appendix stays in the same PDF (<= 50 MB total).
- Describe any agent/LLM use that is an important, original or non-standard part of the approach (checklist item 16).

## Reviewers judge (1-4 each): Quality, Clarity, Significance, Originality; overall 1-6.
Quality = sound, every claim supported, complete; Clarity = reproducible by an expert from the paper; Significance = others would use or build on it; Originality = a new insight or comparison counts, difference from prior work explicit. The task's rubric adds uncertainty reporting, baselines/ablations, scope of each conclusion, honest limitations; negative results are valued. Required sections: abstract, introduction, related work, method, experiments, discussion and limitations, references.

## How accepted papers in this area are written (7 NeurIPS main-track papers, 2023-2025, on LLM-evaluation / benchmark-score prediction; measured)
- Abstract: one paragraph, median 204 words (123-224): context, gap, "we propose", data scale and headline result or guarantee. No citations.
- Introduction: 0.6-1.3k words (1-1.5 pages): concrete problem, why existing practice falls short, the idea, findings, usually a 3-4 item contribution list (4 of 6 parsed); Figure 1 on page 1-2.
- Main text: **figures 4-9 (median 7), tables 0-2 (median 1)**; references 34-110 (median ~63); related work as its own main-text section (4 of 6) or short, with the extended version in the appendix; "limitations" section; appendices of 4-35 pages (proofs, per-dataset results, ablations, protocol detail, reproduction notes).
- Recommended budget: abstract ~200 words; intro ~1 page; related work 0.5; method 1.5-2; experiments 3-3.5; discussion/limitations/conclusion 0.5; 6-8 figures + 1-2 tables; 35-65 references; real data only, held-out protocol stated, several baselines, repeated splits with intervals, ablations.

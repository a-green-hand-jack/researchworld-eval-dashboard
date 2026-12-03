# How accepted NeurIPS main-track papers are written

Measured, not recalled: `scripts/select_sample.py` picks the sample, `scripts/sample_accepted.py` downloads each camera-ready PDF from `proceedings.neurips.cc` and counts; the per-paper rows are in `data/accepted_papers_stats.csv` (run 2026-11-25, PyMuPDF). The PDFs themselves are not kept.

## Sample and its limits
- Population: the 4,034 papers listed at https://proceedings.neurips.cc/paper_files/paper/2024 (NeurIPS 2024; the 2025 index was only partly listed, so 2024 is used; the 2026 papers are not public yet).
- Sample, n = 30: (a) 5 chosen by title for closeness to this study (matrix completion with informative missingness; semi-random matrix completion; observational scaling laws; prediction-powered inference for LLM evaluation; dynamic LLM evaluation); (b) 25 drawn at random (seed 2026) from the 67 papers whose title contains "benchmark" or "evaluat". Group (b) includes off-policy-evaluation papers, so it measures a typical evaluation/statistics paper, not a typical LLM-benchmark paper.
- Counts are regex heuristics on PDF text: a figure/table counts if a main-text line starts "Figure N:" / "Table N:" (a multi-panel figure is one); the main text ends at the "References" heading; references are the largest `[n]` in the bibliography (24 of 30 use numeric style, so `refs` has n = 24). Extraction spills make a few cells wrong (abstract 429 words; introduction 0 and 2,739 words for two papers): use medians and IQRs, not extremes. Nothing here says how likely a paper like these is to be accepted: all of them were.
- These are camera-ready PDFs: NeurIPS 2024 allowed 10 content pages after acceptance (9 at submission). This paper is held to the submission limit of 9 pages.
- No page forbidden by `deliverable.md` was opened or met: no title in the sample or in the lists printed while choosing it concerns predicting scores on unrun benchmarks from a few run ones, and none was read for that.

## Numbers (accepted papers, main text)
| Quantity | median | IQR | range |
|---|---|---|---|
| Main text pages (camera-ready) | 10.0 | 9.8–10.0 | 9.1–10.3 |
| Figures in main text | 4.5 | 2.75–6 | 0–8 |
| Tables in main text | 2 | 0–3 | 0–10 |
| References cited (n = 24) | 62 | 50–81 | 25–120 |
| Abstract words | 190 | 150–226 | 127–326 (one spill at 429) |
| Introduction words | 855 | 711–1,023 | 455–1,455 (two spills) |
| Pages after the main text (references, appendix, checklist) | 22.5 | 16–28 | 13–42 |
| Total PDF pages | 32.5 | 26–37.5 | 23–52 |
The five close papers: figures 3 / 7 / 2 / 0 / 7, tables 2 / 0 / 0 / 0 / 1, references 37 / 110 / 37 / 74 / 120.
Typical shape: about 5 figures + 2 tables in the main text, 50–80 references, and a long appendix (about 13–17 pages beyond references and checklist).

## How the abstracts and introductions are written (read: 3 close papers in full, headings and first pages of the rest)
- Abstract (150–225 words, one paragraph, no citations or equations): (1) what is being done and why it matters, in one or two sentences; (2) the gap or obstacle; (3) "We propose / We study / We show" with the approach; (4) the findings with scale of evidence (e.g. "~100 public models", "~31,000 models", "reducing cost 1000×"); (5) at most one sentence on implication or limits. Observational Scaling Laws gives the evidence scale and three concrete findings; Elo Uncovered states the axioms studied and says the finding is that they are *not always* satisfied (negative findings are published, framed as guidance).
- Introduction (~850 words, 4–6 paragraphs, 1–1.5 pages in this layout): setting and importance with citations; what existing approaches do and what they cannot; the question posed as a sentence ("we primarily ask: Can we reduce this evaluation cost while minimising the prediction error?"); the approach in a paragraph with a first figure on page 1–2 (Figure 1 is a schematic of the setup or method in 2 of the 3 papers read in full, a small experiment in the third); a list or paragraph of contributions with the headline numbers; sometimes a roadmap. Related work is a separate section or placed after the introduction, not inside it.
- Figures carry take-away messages in the caption ("Explain what the figure shows and add a key take-away message to the caption", template).
- Citation density: about 1 reference per 100–150 words of introduction; the empirical-evaluation papers in the sample cite 40–80 works, the survey-like or broad ones up to 120.

## Budget for this paper (to `story-repo`, `paper-repo`, `figtab-repo`)
- Main text: 9 pages hard limit, figures and tables included, references, checklist and appendix outside it (see `VENUE.md`). A text page holds about 500 words (template page 7, line numbers excluded).
- Floats: the outline's 5 figures + 1–2 tables matches the sample median (4.5 figures, 2 tables) but fills about 2.5–3 of the 9 pages at the width in `VENUE.md`; plan prose at about 3,200–3,800 words for the whole main text. Cut from the appendix list first, as the outline says.
- References: 45–70 entries, all verified; fewer is fine, but the sample's lower quartile is 50, and the Related-work groups of the outline (four) need a handful each.
- Appendix: no limit; accepted papers use about 13–17 pages beyond references and checklist; reviewers are not required to read it, so the claims of the main text must stand on the main text.
- Abstract 150–225 words; introduction about 700–1,000 words with Figure 1 on page 1 or 2.

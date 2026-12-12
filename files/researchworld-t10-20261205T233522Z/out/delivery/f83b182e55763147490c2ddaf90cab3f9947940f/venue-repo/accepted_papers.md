# How accepted NeurIPS papers of this kind are written

Corpus: 15 accepted NeurIPS main-track papers (6 of 2023, 6 of 2024, 3 of 2025) on conformal prediction, doubly-robust / efficient estimation, treatment-effect inference, and audit / negative / equivalence results (5 papers: p02, p07, p08, p10, p12). Each acceptance was checked on proceedings.neurips.cc (Abstract-Conference) and the NeurIPS footer of the PDF read. Per-paper record with the PDF URL, captions counted and what was not established: `corpus.md`, `corpus.json`. Counts are of the camera-ready PDFs; intro page lengths, abstract word counts (±2) and paragraph counts (±1) are extraction estimates. **Gap in the corpus:** no paper on semi-supervised mean estimation or classical AIPW; the nearest are p09, p20, p22. n = 15 is a sample to calibrate a budget, not a statistic about NeurIPS.

## Counts (median, min–max)
| quantity (main text) | median | min–max |
|---|---|---|
| figures | 3 | 0–7 |
| tables | 1 | 0–3 |
| figures + tables | 4 | 1–8 |
| references | 58 | 26–129 |
| abstract words | 175 | 126–263 |
| introduction (pages) | 1.5 | 0.6–3.4 |
| page on which the reference list starts | 11 | 10–11 |
| appendix pages (incl. checklist) | 21 | 8–61 |

The main text of these camera-ready PDFs is 10 pages (the camera-ready allowance of one extra page); a submission has 9. So accepted papers fit 4 floats in 10 pages; at 9 pages the same density gives about 3.6.

## How they are written
- **Abstract**: one block, no subheadings. Order: setting/problem → what prior work misses → "we propose/develop X" → the guarantee (validity, bounds, equivalence) → one closing sentence on experiments. None of the 15 states a numerical result (digits appear only as citations or enumerations).
- **Introduction**: opens on motivation or an application, then the limit of existing approaches, often with a stylised example or a preview figure (p12 Fig. 1, p17), then the proposal and contributions. 5 of 15 have an explicit list (3–4 items), 2 have run-in numbered items, the rest a prose "Contributions" paragraph or subsection.
- **Related work**: only 6 of 15 have a related-work section or subsection; the rest fold it into introduction paragraphs ("Additional related work").
- **Body**: setup/preliminaries → method → theory (validity or bounds) → experiments → short discussion. **Limitations in the main text in 12 of 15** (a dedicated section or paragraph in 10).
- **Audit/negative/equivalence papers** (5): state the equivalence or the impossibility as the theorem or headline and give the mechanism; four of the five have limitations in the main text.

## Budget this implies for the study (planning values; the venue itself states no limits on these)
- **Main-text floats: up to 6** (4 figures + 2 tables of the outline) is above the corpus median (4) and inside its range (max 8); acceptable if every float carries a claim. Beyond 6 floats, or a float taller than ~2.6 in, moves to the appendix. Table 2 and Fig. 4 are the first to demote (outline §5 order).
- **References: 35–60** actually read and verified; the corpus median is 58 but its range starts at 26. Do not pad; a narrow area with fewer works is accepted if the positioning is accurate.
- **Abstract: 130–210 words**, in the order above. No corpus abstract has a number; this paper's headline is quantitative (the width gap on the benchmarks), so a number there is the study's choice, not the corpus's practice; state which estimand and which data it is computed on if used.
- **Introduction: about 1–1.5 pages**, ending with a list of 3–5 contributions, with the "we do not claim" scope given in the main text (the outline's §2).
- **Related work: 0.6–1 page** (a short dedicated section is a minority practice, not a problem).
- **Limitations in the main text: yes**, about half a page (12 of 15 do; the NeurIPS checklist item 2 asks for it).
- **Appendix: unlimited; median 21 pages.** Put proofs, per-case tables, sensitivity and illustration runs there; reviewers are not required to read it, so no claim rests on it alone.

## Exclusion-rule note (task `deliverable.md`: record what was met, where, how much read)
While building this corpus, the literature search tool returned the title and a ~300-character snippet of "Prediction-Powered Inference with Imputed Covariates and Nonuniform Sampling" (a NeurIPS-era paper on PPI with imputed covariates; not opened, not in the corpus). A title search for a doubly-robust paper returned "Doubly-Robust Self-Training" (NeurIPS 2023); a count-only text check showed it mentions "prediction-powered" 4 times; it was dropped, none of its content was read, and the file was deleted. Neither is known to be the excluded paper, and the owner of the reproduction notes (`paper-repo`) should record both in them. No paper on shortening PPI intervals at fixed labels, unlabeled data and predictor was searched for, opened or read by venue-repo.

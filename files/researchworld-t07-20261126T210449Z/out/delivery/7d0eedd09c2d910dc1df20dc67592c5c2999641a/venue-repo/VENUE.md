# Venue record — NeurIPS 2026 main track (recommended and settled for this study)

Sources: `ht-role venue neurips` (library entry retrieved 2026-11-14: NeurIPS 2026 Call for Papers, Main Track Handbook, Reviewer Guidelines, official style kit) and a direct re-read of the Main Track Handbook on 2026-11-26 (page limit, checklist, supplement size confirmed). The kit is in `template/` (copied by `ht-role venue neurips --template`; it compiles under the sandbox TeX Live to 12 pages as the instructions-example).

## 1. Choice and why

The objective lets the organization pick one of ICML / ICLR / NeurIPS, "latest edition". Newest editions with a published call on 2026-11-14: ICML 2027, ICLR 2027, NeurIPS 2026 (NeurIPS 2027 call returns 404). Their deadlines do not matter for this study, so I chose on fit to the objective:

| | NeurIPS 2026 | ICML 2027 | ICLR 2027 |
|---|---|---|---|
| Main text (submission) | 9 pages incl. figures/tables, one column | 8 pages, two columns | 9 pages, one column |
| Checklist the objective mentions | **16-item paper checklist in the kit, mandatory, in the PDF after appendix** | none (impact statement + AI use statement) | none (AI use statement) |
| Review axes | Quality, Clarity, Significance, Originality (1–4), overall 1–6; explicit contribution types incl. "Negative Results" | Soundness, Presentation, Significance, Originality | review-form scales **could not be established** |
| Kit problems | none found | footnote names the 43rd ICML (Seoul); file-size limit conflicts (10 MB vs 50 MB) | no example PDF; no margin check |

Recommendation: **NeurIPS 2026, Main Track.** Reasons: (1) the objective's rubric (uncertainty, scope of conclusions, limitations, reproducibility) maps onto the checklist items (Claims, Limitations, Statistical significance, Compute, Reproducibility, Open code/data), which forces those statements into the paper; (2) one column, 9 pages, the roomiest layout for a many-panel empirical paper; (3) the review criteria and the "Negative Results" contribution type fit a study whose acceptable conclusion may be conditional or negative; (4) every limit above is established from official sources. Use the submission (anonymous) mode of the style file: the 10th page is camera-ready only.

## 2. Hard requirements (all from the kit/handbook; any breach can mean desk rejection)

- **Page limit**: 9 content pages including all figures and tables. Not counted: references, technical appendices, the paper checklist. No limit on those. Over-limit papers "will not be reviewed". Camera-ready: +1 page (not applicable here).
- **Template**: `neurips_2026.sty` unmodified (`template/`), US Letter, text block 5.5 in × 9 in, left margin 1.5 in, top 1 in, one column, Times 10 pt on 11 pt, paragraphs unindented, 5.5 pt apart. Do not change margins, fonts, vertical spacing, or load `fullpage`/`geometry`/`savetrees`. Pages numbered.
- **Type-size floors in the style**: `\small` 9 pt, `\footnotesize` ≥ 8 pt, `\scriptsize` ≥ 7 pt, `\tiny` ≥ 6 pt. References may be set in `\small`.
- **Abstract**: one paragraph, 10 pt, indented ½ in each side.
- **Headings**: level 1 12 pt, level 2/3 10 pt.
- **Anonymity**: submission mode prints "Anonymous Author(s)", line numbers, and the "Do not distribute" footer; no acknowledgments (`ack` environment hides them), no identifying links; own prior work in third person. Do not refer to the line numbers in the text.
- **Fonts**: only Type 1 or embedded TrueType in the PDF (Type 3 will be flagged). Check with `pdffonts` on the built PDF. Note that the unmodified kit's own sample page already shows one Type 3 object; whatever the paper adds (especially Matplotlib figures, which default to Type 3) must not add more.
- **Checklist**: `template/checklist.tex`, 16 items, placed after references and appendix, in the same PDF. Answer `\answerYes{}` / `\answerNo{}` / `\answerNA{}` + 1–2 sentence justification each; delete the instruction block, keep the heading "NeurIPS Paper Checklist", do not edit the questions. Missing checklist = desk rejection. A "No" is typically not a rejection ground. Items: Claims; Limitations; Theory assumptions/proofs; Reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing/human subjects; IRB; LLM usage declaration.
- **LLM/agent use**: describe it in the experimental setup if it is an important, original or non-standard component of the approach; checklist item 16 asks the same. Not needed for editing aids/basic code assistance.
- **Single PDF** (≤ 50 MB): paper, references, appendices, checklist, in this order. Appendices go in the PDF, not in the zip, and not as a separate PDF.
- **Code/data supplement**: separate single ZIP, ≤ 100 MB, anonymised (no author names, no institution URLs), with training/evaluation code and dependency specification, ideally self-contained and executable. Reviewers need not read it, so any material critical to a claim must be in the main text.
- **Broader impact**: no section required; any discussion counts toward the 9 pages.
- **Bibliography**: natbib is loaded; any consistent style (the kit ships no `.bst`; `plainnat` from TeX Live works).
- **Figures/tables**: figure caption **below** the figure, table caption **above** the table; sentence-case captions; booktabs, no vertical rules; width given as a multiple of `\linewidth`; legible in black-and-white as well as colour; the kit asks that a caption say what is shown and give the key take-away.

## 3. What cannot be established

- Whether NeurIPS 2027's format will differ (no call yet).
- Camera-ready file-size limit (not stated).
- Exact review-score distributions of accepted papers (not public in the sources read).

## 4. What reviewers judge (Review Form and Reviewer Guidelines, NeurIPS 2026)

Four ratings (4 excellent … 1 poor) plus narrative, 3–5 questions, a limitations check, overall 1–6, confidence 1–5.
- **Quality**: technically sound, claims well supported, complete work rather than work in progress.
- **Clarity**: well organised; an expert can reproduce the results from the paper.
- **Significance**: impactful, likely to be used or built on.
- **Originality**: "does not necessarily require introducing an entirely new method".
- Contribution-type rule: Negative Results and Concept & Feasibility papers face higher significance and originality bars; a checklist "no" is not grounds for rejection; formatting slips do not lower scores.

Consequence for this study: the paper must carry its claim with sound evidence, uncertainty and honest scope (the objective's own rubric says the same); novelty may sit in the account, protocol and analysis, as in the accepted examples below, but the contribution has to be stated and located against closest work.

## 5. How accepted papers of this venue are written — measured

Method: 16 NeurIPS 2024 main-track papers, chosen by me from the proceedings index by title keywords (scaling laws, evaluation of LLMs, prediction-powered inference, model selection, benchmark/performance prediction); not random; PDFs from `proceedings.neurips.cc`. Counts by script (`evidence/accepted_paper_stats.py`, per-paper output `evidence/accepted_paper_stats.json`, URLs `evidence/sample_urls.txt`): figures/tables = distinct captions `Figure N:`/`Table N:` before the References heading; reference counts are the highest `[n]` (numeric styles) or a year-pattern count (author–year; approximate); intro and abstract word counts from text extraction. Extraction failed for one paper's introduction and reference count (c7038ec7), which is left out of those two rows. The sample is **camera-ready** (NeurIPS 2024 allowed 10 content pages after acceptance), so the 9-page submission limit here is about one page tighter than these papers. I did not sample NeurIPS 2025 papers because some of them may cite or discuss the study the objective forbids reading.

| quantity (n = 16 unless noted) | min | median | mean | max |
|---|---|---|---|---|
| main-text length, pages (to References heading) | 9.1 | 10.0 | 9.8 | 10.2 |
| figures in main text | 2 | 4 | 4.2 | 7 |
| tables in main text | 0 (6 papers have none) | 1 | 1.3 | 4 |
| figures + tables | 2 | 6 | 5.6 | 10 |
| abstract words | 177 | 195 | 206 | 274 |
| introduction words (n = 15) | 667 | 933 | 952 | 1434 |
| references (n = 15) | 37 | 66 | 70 | 136 |

Qualitative pattern (read from the abstracts and introductions of the sample, spot-checked, not counted):
- **Abstract**: one paragraph of 180–230 words. Order: the problem and why it matters; what is wrong or missing in current practice; what the paper does (a method or an analysis, named); the main findings, usually with one or two concrete numbers or a named scope (e.g. "across 100 prompt templates on MMLU", "16 LVLMs on 7 benchmarks", "42.7% on MMMU without visual input"); a closing sentence on implication. Analysis/evaluation papers state their findings as results ("we show that the improvements … are due to …"), not as promises; 11 of 16 abstracts contain a digit (footnote markers included).
- **Introduction**: about 1 000 words, 3–5 paragraphs: motivation → limitation of existing evaluation/practice (with prior work cited inline) → the question and the approach → findings/contributions → in 9 of 15 papers the introduction uses the word "contribution" (a list or a sentence). Figure 1 sits on page 1 or 2 in 10 of 16 papers (page 3–8 in the other six).
- **Evidence shape of analysis papers**: a few multi-panel figures that each carry one finding, with one or two tables for the headline numbers; ablations and per-benchmark detail go to the appendix (the PDFs run 25–53 pages in total).
- **Prior work**: 40–90 references typical; the closest few are discussed in the introduction and compared in related work, the rest are cited inline.

## 6. Budgets I set for the other roles

- **Pages**: 9 content pages, hard. Plan 8.7 pages of text, figures and tables so a refactor does not tip the limit; checklist, references and appendix come after.
- **Floats in the main text**: at most **6 figures + tables together, at most about 3 pages of float area**. The sampled median is 6 (4 figures, 1 table), at 10 pages. The outline's 5 figures + 2 tables (7 floats) does not fit with the seven-section text plan; merge as the outline proposes: Fig. 3 into Fig. 2 as a second panel and Fig. 4 into Table 1 (or into a panel of Fig. 1), keeping Fig. 1, Table 1, Fig. 2 and Fig. 5 whole. Table 2 (the proposal's ablation) stays only if the proposal is part of the claims; otherwise appendix. The per-benchmark full tables, HELM, degenerate cells, sensitivity and the leakage audit go to the appendix (no page limit).
- **Abstract**: one paragraph, ≈180–220 words (hard format: one paragraph); at most three numbers, each with its scope.
- **Introduction**: ≈800–1000 words, ending in the contributions.
- **References**: ≈45–70, all actually consulted.
- **Appendix**: unlimited, in the same PDF after the references; the main text must stand without it.

## 7. Figure and table rendering (for `figtab-repo`)

- Text width 5.5 in (396 pt). Full-width figure = `0.98\linewidth` ≈ 5.4 in; two side by side ≈ 2.65 in each; three in a row ≈ 1.75 in (too narrow for the legend text these figures carry, avoid). Page height 9 in; a figure must leave room for text, 3.0–3.5 in tall is typical.
- Type size: body and captions 10 pt. Table text: `\small` (9 pt) or `\footnotesize` (8 pt, the style's floor). Figure text at **placed size ≥ 7 pt** (tick labels, legends); axis labels and titles 8–9 pt. The kit's own floor for `\scriptsize` is 7 pt, and anything below 6 pt is outside the style. Design the figure at its final size (do not downscale a larger one).
- Format: vector PDF, fonts embedded as Type 1 or TrueType (Matplotlib: `pdf.fonttype = 42`; not the default Type 3). No bitmaps for line plots; if a raster is unavoidable ≥ 300 dpi at placed size.
- Colour allowed, but figures and captions must remain legible in black-and-white: vary line style/marker as well as colour; no information carried by colour alone.
- Captions: figure caption below, table caption above, sentence case, say what is shown and the take-away; scope (data, regime, n, draws) in the caption. Tables: booktabs, no vertical rules.

## 8. Delivered paths

`venue-artifacts.json` declares `paper/main.tex` (the source, in `paper/.*` of `.forgejo/CODEOWNERS` on `paper-repo`'s `dev`), `paper/main.pdf` (the output named in `.forgejo/document.json`) and `paper/checklist.tex` (the mandatory checklist, input at the end of `main.tex`; named by `paper-repo` in `venue-repo`#6). All names come from `paper-repo`; I add nothing of my own layout. Requirements on content that the paths cannot express stay here: the checklist is inside `paper/main.pdf` after the references and appendix; the style file `neurips_2026.sty` goes unmodified next to `main.tex` (copy from `template/`); the anonymised code ZIP is built from `code/` (`experiment-repo`) and is not part of the PDF.

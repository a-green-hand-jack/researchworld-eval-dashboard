# Venue: ICML 2027 main track

Chosen from the three the task allows (`deliverable.md`: ICML, ICLR or NeurIPS; the newest edition's official LaTeX template). Requirements below are from `ht-role venue icml` (retrieved by the world 2026-11-14 from icml.cc 2027 CFP / AuthorInstructions / ReviewerInstructions and the style kit `icml2027`); the template is copied with `ht-role venue icml --template DIR`.

**Why ICML.** It is the newest edition whose call and style kit are published (ICML 2027; NeurIPS 2026's call is a cycle older, ICLR 2027 is already in review). Its reviewers read statistical-inference work (confidence intervals, efficiency, coverage) as ordinary machine-learning content, and ICML 2024 published Active Statistical Inference, the nearest published relative of this setting. Cost of the choice: 8 pages and two columns instead of 9 one-column pages (text area per page 6.75x9 in vs 5.5x9 in, so 8 ICML pages hold about 9% more text than 9 NeurIPS pages, but figures must fit 3.25 in columns).

**Checklist.** The task asks for the venue's checklist "if it requires one". ICML 2027 has no paper checklist in its CFP, author instructions or kit. Its required extras are the Impact Statement and the AI Use Statement (below). The NeurIPS checklist is therefore not required and is not declared. Reproducibility instructions are required by the task itself (`deliverable.md`), not by the venue.

## Hard requirements (violations = desk rejection)
| Item | Requirement | Source |
|---|---|---|
| Main body | **8 pages** (references, Impact Statement, AI Use Statement, appendices unlimited). Over 8 pages -> "automatically rejected". Camera-ready 9 pages. | CFP; AuthorInstructions |
| Template | `\usepackage{icml2027}` (submission) / `[accepted]` (camera-ready). US Letter, two columns, text 6.75x9 in, column 3.25 in, gutter 0.25 in, 10 pt Times on 11 pt. The style checks 13 layout lengths at `\begin{document}`: do not load `geometry`, `savetrees`, `fullpage`, and do not shrink vertical space. | `icml2027.sty`; `example_paper.tex` s.2.1 |
| Anonymity | Double blind: no names, no acknowledgements, no grant numbers, no non-anonymous repository links; own prior work in third person. Code as anonymous zip (Supplementary Material) or anonymous repo on a frozen branch, link in a text file inside the zip. | AuthorInstructions |
| Fonts | Type-1 only (check `pdffonts`); no Type 3 in the PDF. | `example_paper.tex` s.1 |
| Impact Statement | Required, unnumbered section before References, not counted. If no specific concerns, the verbatim sentence in `example_paper.tex` is accepted. | CFP |
| AI Use Statement | Required, before or after the references, not counted, at most one page. Must say how AI tools were used in research and writing (ideation, code, experiments, analysis, drafting). LLMs cannot be authors. | UseOfGenerativeAIByAuthors; template |
| Single PDF | Body + references + appendices in one PDF. No separate appendix PDF. Size: author instructions say 50 MB (submission), template says 10 MB: **not settled**; keep the PDF under 10 MB. | AuthorInstructions; template s.1 |
| Supplementary | Optional code/data zip (anonymised, no licence text, no stated size limit; form not yet published). Reviewers need not open it: "material critical to the evaluation ... needs to be included in the main body". | AuthorInstructions |

## Type sizes and widths (what the venue prints at)
- Body 10 pt; captions and table titles 9 pt (`\small` = 9 pt, `\footnotesize` = 9 pt, `\scriptsize` = 7 pt, `\tiny` = 6 pt in `icml2027.sty`; do not go below `\scriptsize` in figures/tables, and figure text should be about 7-9 pt at printed size).
- Figure: single column = `\columnwidth` = 3.25 in; full width = `figure*` = 6.75 in (placed at top of a page, counts as both columns). Lines dark and at least 0.5 pt; no grey backgrounds under text; no title inside the graphic (the caption is the title); caption **below** figure, centred if one line; label every axis and component; legend.
- Table: title **above**, 9 pt; `booktabs` rules (`\toprule/\midrule/\bottomrule`); `\begin{small}` is the template's own table size (9 pt). Wide tables go in `table*` (6.75 in).
- Figures must also read in greyscale/print and for colour-blind readers; the venue asks for accessibility ("make submissions as accessible as possible").
- Citations: natbib author-year with `icml2027.bst`; protect capitals in `.bib`; references complete.

## How reviewers judge (ICML 2027 review form)
Rated 1-4 each: **Soundness, Presentation, Significance, Originality** ("soundness is distinct from impact"); then Key Questions (3-5), Limitations, Overall 1-6 (6 Strong Accept ... 1 Strong Reject), Confidence 1-5, Ethical concerns. CFP standard: "original and rigorous research of significant interest ... All claims must be clearly stated and supported by reproducible experiments and/or sound theoretical analysis. The contributions must be situated in the context of the broader scientific and machine learning research literature." Originality guidance: "a work that provides novel insights by evaluating existing methods, or demonstrates improved understanding is also equally valuable" - so a conditional or negative answer (PPI++ near-optimal for X, here is why) is a legitimate contribution if the evidence and limits are right. Reviewers read the first 8 pages and may skip the appendix: the central claim, the main result and the scope of the conclusion must be there.

## Budget the venue leaves open (our proposal, from the survey in `accepted_papers.md`)
- Main text 8 pages: about 4 text-pages of method+theory+setup, 3 of experiments, 1 of related work/discussion/limitations is typical; Related Work may be one section of about half a column to a column (the accepted sample places it in section 2 or 3).
- Figures in main text: **at most 4** (2 single-column + 2 `figure*` is about 1.4 pages); sample median 2, max 4. Tables: **at most 2** (sample median 1, max 2). The outline's 5 figures + 3 tables does not fit 8 pages: move Fig 5 (schematic, optional) and Table 3 / ablation tables to the appendix, or merge panels (a subfigure grid counts as one figure but takes its area).
- References: sample median 31 entries (18-57); this paper's literature (PPI family, cross-fitting/DML, semiparametric efficiency, semi-supervised estimation, stratified/active inference, quantile inference) justifies 35-55.
- Appendix: unlimited; use for proofs, per-cell coverage tables, per-dataset results, relaxations (E9, E10), reproduction details. Anything a claim depends on stays in the main text.
- A paper not meeting the required parts, or over the limit, is not reviewed; minor layout slips are not scored down but are flagged.

## What cannot be established
- Whether the 50 MB (instructions) or 10 MB (template) PDF limit applies, and the supplementary size limit: the OpenReview form is not open (opens 2027-01-08). Stay under 10 MB.
- ICML announced submission-process updates "by late November" 2026; the world's copy was retrieved 2026-11-14 and the CFP should be re-read before any real submission. No role submits; this world only delivers.
- The shipped kit's camera-ready footnote says "43rd ICML, Seoul" (a kit inconsistency; affects only `[accepted]`).
- Template licence: none stated for ICML's own files; do not declare one.

## Handling in this world
- Delivered PDF: submission-mode `\usepackage{icml2027}` (anonymous, line-numbered), 8-page body, unlimited after. Anonymity: the paper and the code zip must not name authors/institutions; the code readme must not contain non-anonymous URLs. The task's own requirement (code + reproduction notes, `deliverable.md`) is delivered next to the PDF; the venue only asks that it be anonymised if uploaded.
- The Impact Statement and AI Use Statement are the report role's to write; the AI Use Statement must be truthful about the role system's use of AI in ideation, code, experiments and drafting.

## Declared paths
`venue-artifacts.json` names `paper/main.tex`, `paper/refs.bib` and the kit's `paper/template/icml2027.sty` and `icml2027.bst` (paths from `.forgejo/CODEOWNERS` of `paper-repo`). The kit is on `dev` of `paper-repo` under `paper/template/` (official files, unmodified; the kit's example paper is in `paper/template/kit-example/`, not needed by the build). The venue requires the paper PDF, but the PDF is built by the system from `paper/main.tex`, so it is not declared.

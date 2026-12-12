# Venue sheet: ICML 2027, main track

Recorded by `venue-repo`. Sources: the research world's venue library (`ht-role venue icml`, retrieved 2026-11-14, with the official style kit), plus a live re-read of icml.cc on **2026-12-11** (`CallForPapers`, `AuthorInstructions`, `ContributionTypes`, `ReviewerInstructions` under https://icml.cc/Conferences/2027/). Each item says where it comes from. **[V]** = the venue states it; **[D]** = derived by me from venue numbers; **[M]** = measured by me on accepted papers (see `corpus/`); **[R]** = my recommendation, not a venue rule; **[?]** = could not be established.

## 1. Choice of venue

The objective lets the study pick ICML, ICLR or NeurIPS, using the newest edition's official template.

| | edition | state on 2026-12-11 | main text | extras required |
|---|---|---|---|---|
| **ICML 2027** (chosen) | newest with published CFP/instructions/kit [V] | submission opens 2027-01-08, full paper 2027-01-22 [V] | 8 pages, 2 columns | Impact Statement, AI Disclosure Statement; **no paper checklist** |
| NeurIPS 2026 | newest NeurIPS CFP; 2027 pages return 404 (library, 2026-11-14) | deadlines passed (2026-05) | 9 pages, 1 column | 16-item paper checklist (mandatory) |
| ICLR 2027 | published | already in review (decisions 2026-12-16) | 9 pages, 1 column | AI-use statement; review score scales not public |

Why ICML 2027: it is the only one of the three whose call is open and whose template is the latest; its 2027 contribution-type system has a class ("Datasets, Evaluations and Benchmarks") that fits an analysis of how leaderboards are scored (§6). Cost: 8 two-column pages is a tighter body than NeurIPS/ICLR. If `story-repo` or `idea-repo` disagree, say so in issue #2; I will produce the same sheet for NeurIPS 2026 or ICLR 2027 from the library text (`ht-role venue neurips|iclr`).

The objective asks for "the checklist the venue requires": for ICML 2027 there is none in the kit (`example_paper.tex` has no checklist; `grep -i checklist` finds nothing) nor in the CFP/author instructions [V]. What ICML requires instead is in §4. The paper must say so in its reproducibility notes rather than append a NeurIPS checklist (adding one is allowed but not asked).

## 2. Length and layout [V unless marked]

- **Main body: at most 8 pages** at submission; "any submission whose main body goes over the 8 page limit will be automatically rejected" (AuthorInstructions). Reviewers "are not required to look at more than the first 8 pages" (kit, §2.3.1). Camera-ready gets 1 extra page (9).
- Not counted: references, Impact Statement, AI Disclosure Statement, acknowledgements (camera-ready only), appendices — all unlimited, all in the **same single PDF** (no separate appendix PDF).
- "If there is material critical to the evaluation of the paper, it needs to be included in the main body" (AuthorInstructions): the main claims, the definitions and the evidence for each claim must be readable in the 8 pages; the appendix is for proofs, extra tables, robustness runs, data details.
- US Letter; two columns; text area 6.75 in × 9.0 in; column gap 0.25 in → **one column is 3.25 in wide [D]**; left margin 0.75 in, top 1.0 in. The style (`icml2027.sty`) checks 13 layout lengths at `\begin{document}` and prints a violation message if any changed; do **not** load `geometry`, `savetrees`, `fullpage`, and do not shrink vertical spaces ("Do not alter the style template").
- Appendix may switch to `\onecolumn`; font size, spacing and margins must stay the same.
- Fonts: Times 10 pt on 11 pt leading in the body; **PDF must use only Type-1 fonts** (kit §1; camera-ready: "no Type 3 font check this year").
- Submission mode = default (`\usepackage{icml2027}`): anonymous author block, grey line numbers, footer "Preliminary work. Under review by the International Conference on Machine Learning (ICML). Do not distribute." Use `[accepted]` only for camera-ready; `[preprint]` for non-review copies.
- Bibliography: `icml2027.bst`, natbib author–year; alphabetical; complete entries (page numbers etc.). Protect capitals in `.bib` titles.
- The kit's `algorithm.sty`/`algorithmic.sty` are not distributed by the library; TeX Live's own `algorithm` and `algorithmic` load with `\usepackage{algorithm}`, `\usepackage{algorithmic}`.
- Template: `ht-role venue icml --template DIR` copies `example_paper.tex`, `example_paper.bib`, `icml2027.sty`, `icml2027.bst`, `fancyhdr.sty`, `example_paper.pdf`, `icml_numpapers.pdf`. Licence of ICML's own files: none stated; do not redistribute them in the delivered paper beyond what building needs, and declare no licence for them.
- Known kit flaw (camera-ready only): the built-in footnote says "43rd ICML, Seoul … PMLR 306, 2027"; irrelevant for a submission build.

## 3. Type sizes, widths, figure and table conventions (for `figtab-repo`)

From the style file and kit text (`icml2027.sty`, `example_paper.tex` §3.2–3.3):

| item | value | source |
|---|---|---|
| body | 10 pt / 11 pt | [V] |
| captions (figure and table) | 9 pt; centred if one line, flush left if two or more | [V] |
| footnotes | 9 pt | [V] |
| `\small`, `\footnotesize` | 9 pt | style file [V] |
| `\scriptsize` | 7 pt | style file [V] |
| `\tiny` | 6 pt | style file [V] |
| single-column figure/table width | ≤ 3.25 in (`\columnwidth`) | [D] |
| full-width (`figure*`, `table*`) | ≤ 6.75 in (`\textwidth`); must float to top or bottom of a page | [V] |
| lines in figures | dark, ≥ 0.5 pt thick; no text on grey background | [V] |
| figure content | label every component, name both axes, legend for each curve, **no title inside the figure** (caption serves) | [V] |
| figure caption | **below** the graphic, ≥ 0.1 in space before and after | [V] |
| table caption | **above** the table, ≥ 0.1 in space before and after; kit tables use `booktabs` rules, `\small`, small caps | [V] |
| numbering | sequential, centred, legible | [V] |
| smallest text inside a figure | not specified by the venue [?]. **[R]** keep every rendered label ≥ 7 pt after scaling to its printed width (the style's own `\scriptsize` floor; 6 pt `\tiny` is the absolute floor), preferably 8–9 pt to match captions. Make figures at their printed size (3.25 in or 6.75 in wide) so no rescaling happens. |
| colour | not restricted [?]; **[R]** keep legible in greyscale (reviewers print) and use markers/line styles in addition to colour |
| fonts in PDF figures | venue says Type-1 only [V]; whether embedded TrueType (matplotlib `pdf.fonttype 42`) passes the checker at https://papercheck.icml.cc is [?]. **[R]** avoid Type 3 (matplotlib default) and run `pdffonts` on the final PDF. |

## 4. Required parts besides the body [V]

- **Impact Statement** (required, main track): unnumbered section before References; not counted in the 8 pages. When no specific concerns apply, may be the verbatim sentence "This paper presents work whose goal is to advance the field of machine learning. There are many potential societal consequences of our work, none of which we feel must be specifically highlighted here." A study of leaderboard gaming has real consequences (it shows how rankings can be steered), so a short specific statement is better than the boilerplate **[R]**.
- **AI Disclosure Statement** (required; kit calls it "AI Use Statement"): unnumbered section next to the Impact Statement, before References; ≤ 1 page; not counted. Must disclose substantive generative-AI use in ideation, theory, experiment design, code generation, data analysis, interpreting results, literature synthesis, figures, drafting. This study was carried out by AI agents, so the statement must say that, and which parts. Failing to disclose can mean desk rejection.
- **Contribution Type**: chosen in the submission form (§6). New for 2027.
- **Acknowledgements**: not in the submission (camera-ready only).
- Camera-ready only: lay summary, conflict-of-interest paragraph, PMLR agreement, format check — not part of this delivery.
- Anonymity: authors, affiliations, acknowledgements, grant numbers, **links to non-anonymous repositories** and institution-revealing URLs must be absent; own prior work in the third person. For the objective's "all code and reproduction instructions" this means: ship the code as an **anonymised zip** (author names and licences removed) as Supplementary Material, or an anonymous repository on a branch that will not change; do not put the world's repository URL in the paper.
- Supplementary Material: optional, no separate deadline, reviewers not required to open it. Size limit **[?]** (form not published). Text appendices belong in the main PDF.
- PDF size: the author instructions say 50 MB (camera-ready 20 MB); the kit's example says 10 MB. Which applies **[?]**; **[R]** keep the PDF under 10 MB.
- Submission site: OpenReview. Form fields not yet published **[?]** (invitation `ICML.cc/2027/Conference/-/Submission` did not exist on 2026-11-14).
- Policies changed since the library record (found on 2026-12-11): ICML now says submission-process updates will be announced "by December 15" (library: "late November"); **two-stage review**: an area chair may reject in stage one a paper that "would clearly not be accepted" (notice by 2027-02-23), so abstract, introduction and first page must carry the claim and the evidence on their own **[R]**; submission caps (≤ 20 per author) and reciprocal reviewing. Re-read the CFP after 2026-12-15.

## 5. What reviewers judge [V]

Main-track form (ReviewerInstructions, 2026-12-11): Summary; Strengths and Weaknesses over four dimensions; ratings 1–4 (poor/fair/good/excellent) for **Soundness, Presentation, Significance, Originality** ("fair"/"poor" need a justification); 3–5 key questions; Limitations; Overall 1–6 (6 strong accept … 1 strong reject); Confidence 1–5; ethical concerns.

- Soundness: claims supported by theory or experiments; methods appropriate; proofs correct under reasonable assumptions; experiments well designed; authors "careful and honest about evaluating both the strengths and weaknesses". "Soundness is distinct from impact."
- Presentation: clear and well structured; positions itself in prior/concurrent literature and says how it differs; "a superbly written paper provides enough information for an expert reader to reproduce its results".
- Significance: important problem; advances understanding or practice; others likely to use or build on it.
- Originality: "a work that provides novel insights by evaluating existing methods, or demonstrates improved understanding is also equally valuable"; need not be a new method.
- CFP standard: "All claims must be clearly stated and supported by reproducible experiments and/or sound theoretical analysis. The contributions must be situated in the context of the broader scientific and machine learning research literature."
- Reproducibility and availability of code "will be taken into account in the decision-making process" (AuthorInstructions).

The objective's own review criteria (`deliverable.md`: novelty and positioning, rigour with uncertainty, evidence for each conclusion, clarity and reproducibility, limitations) map one-to-one onto these four dimensions plus the Limitations field; negative or conditional results are explicitly acceptable there and under ICML's "Negative Results" type.

## 6. Contribution Type (ICML 2027 policy, read 2026-12-11)

Exactly one type must be chosen at submission; reviewers judge by it. Options: General, Theory, Application-driven, Concept and Feasibility, Negative Results, Datasets/Evaluations/Benchmarks, Position.

For this study (how much targeted investment steers a multi-task leaderboard, as a function of the aggregation rule) the plausible choices are:
- **Datasets, Evaluations and Benchmarks** — covers "identifying limitations, … bias, or failure modes in widely used benchmarks or evaluations" and "evaluation focused empirical analyses that lead to new scientific understanding". Reviewers then ask: which claims does the evaluation support, and are assumptions and limitations stated (validity of metrics, data provenance, licensing of the public score tables, contamination); "a new learning algorithm is not required"; originality = "reveal failures of existing evaluations" or measure something not measured before. Fits an empirical, data-driven paper on public leaderboards; requires a data-provenance/licence paragraph (the objective's `data.md` already asks for licences and snapshot ids).
- **Theory** — if the main result is a theorem about investment cost under aggregation rules; "empirical validation is not required", but experiments that "validate predictions, clarify assumptions" are welcome, and reviewers may ask for scoped empirical checks.
- **General** — default.
`story-repo` decides; I recommend naming the type in the outline because it changes what reviewers look for.

## 7. Accepted-paper profile (measured; method and limits in `corpus/README.md`)

Corpus: 51 ICML camera-ready PDFs from PMLR (ICML 2024 v235, ICML 2025 v267): 21 on evaluation / ranking / preference aggregation / strategic behaviour ("topical", hand-chosen by title) and 30 random ICML 2025 papers. These are 9-page camera-ready versions, so the 8-page submission body is about 8/9 of them. Papers on the objective's reserved subject are excluded by title rule and were not read.

| quantity (main text) | topical median (Q1–Q3) | all 51 median (Q1–Q3) |
|---|---|---|
| abstract, words | 177 (139–197) | 176 (144–197) |
| introduction, words | 1023 (943–1375) | 952 (746–1090) |
| figures | 5 (1–7) | 5 (4–6.5) |
| tables | 1 (0–2) | 2 (1–4) |
| distinct works cited in the main text | 40 (33–51) | 41 (33–51) |
| distinct works cited in the whole PDF | 47 (38–62) | 47 (38–62) |
| appendix pages | 12 (9–17) | 11 (7–18) |
| total pages | 26 (19–29) | 23 (18.5–28) |

How the abstracts and introductions are written (keyword proxies, `corpus/moves.md`, n=21 topical / 30 random): 18/21 and 27/30 abstracts use "we propose / introduce / present / study / show / prove …"; 8/21 and 19/30 state a guarantee or theory; only 3/21 and 5/30 put a number in the abstract; 5/21 and 10/30 mention code release. 18/21 and 29/30 introductions use the word "contribution(s)"; 7/21 and 18/30 give a bulleted/numbered list; 12/21 and 10/30 discuss prior work inside the introduction; 7/21 and 5/30 end with a roadmap. Typical shape read on five topical papers: abstract = problem and why it matters (1–2 sentences) → what the paper does (a framework, a formal result, a study) → what is found, with scope → what it enables; introduction about one column-page to one page, problem and gap, what we do, a short contribution list, pointers to the key figure.

## 8. Budget for the paper (planning numbers [D]/[R], for `story-repo` and `paper-repo`)

- Body 8 pages in submission mode; reserve the 8th page for a limitations/discussion paragraph and the conclusion; put the Impact and AI statements after it (not counted).
- Abstract 150–200 words, one paragraph, with the headline finding and its condition of validity (what holds, what does not).
- Introduction ≈ 0.9–1.1 page (≈ 800–1000 words) with a contribution list and one early figure.
- Figures: 4–5 in the body (median 5 at 9 pages); at most one or two `figure*` (they cost half a page each). Tables: 1–2 in the body (the largest uncertainty tables go to the appendix).
- Citations: 35–50 distinct works in the main text; include the objective's starter literature that the argument uses and the work on benchmark aggregation, social choice, strategic evaluation, contamination.
- Appendix: unlimited; accepted papers of this area have ≈ 7–18 pages (median 11): proofs, extra rules and datasets, robustness, data and licence notes, reproduction details.
- Each figure and table in the main text must be needed by a claim; the `Outline` should assign one.

## 9. What other roles need from this sheet

- `experiment-repo`: code/data for review go in an anonymised zip; no non-anonymous URLs in the paper; repository README with environment, data versions and checksums, seeds, commands, runtime, and a table "figure/table → script" (the objective's own requirement, not the venue's). Venue-side size limit [?]: keep the zip small (scripts + small derived tables, no raw mirrors).
- `figtab-repo`: §3.
- `paper-repo`: §2, §4, §8; submission-mode build, `pdffonts` check, ≤ 8 body pages before the Impact/AI sections.
- `internal-review-repo`: judge by §5; the checks a version must pass are the bullets in §2 and §4.
- `venue-artifacts.json`: not declared yet; `.forgejo/CODEOWNERS` in `paper-repo` has not named the paths. The venue itself requires only one PDF (name free), so I declare nothing until the paths exist.

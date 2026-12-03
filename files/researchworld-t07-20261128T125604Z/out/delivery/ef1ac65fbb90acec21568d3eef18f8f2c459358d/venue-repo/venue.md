# Venue: NeurIPS 2026, Main Track

Recorded 2026-11-28 by `venue-repo` from the venue's own pages and the official style kit (`ht-role venue neurips`, retrieved 2026-11-14; kit files copied unchanged to `venue/` of the delivery). Every requirement has its source in parentheses. "Established" means a venue page or the kit says it; "recommendation" means my reading for this study, not a venue rule.

## 1. The choice, and why

The task (`deliverable.md`) lets the study pick ICML, ICLR or NeurIPS, use the newest edition's official template, keep to its main-text page limit, and fill in the checklist the venue requires with the paper.

**Chosen: NeurIPS 2026, Main Track** (newest edition with a published call; the 2027 call returns 404 on 2026-11-14).

| | NeurIPS 2026 | ICLR 2027 | ICML 2027 |
|---|---|---|---|
| main text | 9 pages, one column, 5.5 x 9 in | 9 pages, same block | 8 pages, two columns, 6.75 x 9 in |
| required extra | 16-item paper checklist (the task names it) | AI-use statement | impact + AI-disclosure statements |
| review criteria in writing | all four rated criteria and their definitions found | score fields "could not be established" | found; but ICML still announcing process changes "by late November" and its kit has a wrong edition footer |
| file size | 50 MB | 50 MB | sources disagree (10 MB vs 50 MB) |

Reasons: the task itself names the NeurIPS checklist; its review form and criteria are fully documented; every limit is unambiguous; and single-column 9 pages hold the figures and tables the outline asks for without two-column squeezing. The cost: a smaller text area than ICML's 8 two-column pages (about 49.5 against 54 in units of page width x 9 in), so the main text must be written tight.

## 2. What the venue requires

### Length and layout (all as enforced by `neurips_2026.sty`)
- **Main text: 9 content pages including all figures and tables.** Not counted: references, appendices, the checklist, acknowledgments (hidden at submission). Over-length papers "will not be reviewed". Camera-ready would be 10 pages; the study is delivered at the 9-page submission limit (Handbook; `neurips_2026.tex` s1.1).
- US Letter; text block 5.5 in wide x 9 in high, left margin 1.5 in, top 1 in; one column; Times 10 pt on 11 pt leading; paragraphs unindented. Do not change margins, font sizes or style parameters, and do not load `fullpage`/`geometry` tricks (desk-rejection ground).
- Type-size floors in the style: `\tiny` >= 6 pt, `\scriptsize` >= 7 pt, `\footnotesize` >= 8 pt, `\small` 9 pt (references may use `\small`). Captions default to body size (no caption package).
- Default mode (no `final`/`preprint` option): anonymous author block, line numbers, footer "Submitted to ... NeurIPS 2026. Do not distribute.", `ack` hidden. **Recommendation: build the delivered versions in this default mode** so that the 9-page budget is the one enforced; add `final` only if the user later asks for a camera-ready.
- Fonts in the PDF: Type 1 or embedded TrueType only; Type 3 fonts are queried. **Matplotlib writes Type 3 by default**: figures must set `pdf.fonttype = 42` (and `ps.fonttype = 42`) or be saved so that fonts are embedded as TrueType/Type 1. Measured 2026-11-28: the unmodified kit (`neurips_2026.tex`, built alone with TeX Live) already contains one nameless Type 3 font, so a single Type 3 entry in `pdffonts` that also appears in the kit's own build is not an author violation; check that figures add none. Also, figure text is rescaled when a PDF is included at a width other than its page width (`bbox: tight` changes the page width), so check the effective size, not the drawn size.
- Figures: "neat, clean, legible", dark lines, caption after the figure with a key take-away message, sentence-case caption; legible in black and white as well as colour. Tables: centred, caption before the table, **no vertical rules**, `booktabs` suggested.
- Citations: `natbib` is loaded by the style (pass `numbers, compress` through `\PassOptionsToPackage` if wanted); the kit has no `.bst`; any style is allowed so long as the layout rules hold.

### Required parts
- **Paper checklist: mandatory**, after the references and appendix, outside the page limit; papers without it are desk-rejected. 16 items (claims; limitations; theory; reproducibility; data/code access; experimental details; statistical significance; compute resources; code of ethics; broader impacts; safeguards; licences; new assets; crowdsourcing; IRB; LLM usage). Answer `\answerYes{}`, `\answerNo{}` or `\answerNA{}` with a 1-2 sentence justification, remove the instruction block, keep the heading, do not edit the questions (`checklist.tex`). A "No" is "typically not grounds for rejection"; an unjustified "Yes" is worse than an honest "No".
- **LLM use** must be described in the experimental setup (or equivalent) if it is an important, original or non-standard component; agents cannot be authors; checklist item 16. **Recommendation: this study was carried out by LLM agents (ideas, code, analysis, writing). State that in the paper (setup or reproduction appendix) and in item 16.**
- No "Broader impacts" section is required; any such discussion counts toward the page limit.
- Task additions (from `deliverable.md`, not venue rules): abstract, introduction, related work, method, experiments, discussion and limitations, references; reproduction notes; the independence record that the Brief says must travel into the reproduction appendix.

### Supplementary and artefacts
- Text appendices go in the same PDF after the references (no separate PDF); reviewers need not read them, and "the paper must stand alone without them": **every claim's main evidence has to be in the 9 pages.** Appendix length is unlimited; it should hold per-benchmark tables, ablations, the cross-fitting ablation, the independence record, the full protocol detail.
- Code and data: a separate anonymised ZIP up to 100 MB (training/evaluation code, specification of dependencies, ideally self-contained and executable); no links that reveal identity. In this world the code ships in `code/` and the commands in `REPRODUCE.md` of the delivery; the task asks that every table and figure be mapped to its script, so `REPRODUCE.md` carries that map.
- One PDF, max 50 MB, via OpenReview. (No role submits; this is the format the version is judged against.)

### Not established
- Whether NeurIPS 2027 will change any of this: its call was not published on 2026-11-14.
- No venue rule on text size inside figures: the venue sets only the LaTeX floors above. My figure rule (section 4) is a recommendation.
- Camera-ready file size limit: not stated.
- The kit has no example PDF and no licence statement; template files are copied unchanged into `venue/`.

## 3. How reviewers judge (the standard)

The form (Handbook, Review Form): summary; strengths and weaknesses along **Quality, Clarity, Significance, Originality** (each rated 4 excellent .. 1 poor); 3-5 questions; limitations; overall 1-6 (6 strong accept, 5 accept, 4 borderline accept, 3 borderline reject, 2 reject, 1 strong reject); confidence 1-5; ethics flags; formatting concerns (which should not lower the score).

Definitions (Reviewer Guidelines):
- **Quality**: technically sound, claims well supported, complete work rather than work in progress.
- **Clarity**: clearly written and organised; "enough information for an expert reader to reproduce its results".
- **Significance**: impactful for the community; others likely to use or build on it.
- **Originality**: "does not necessarily require introducing an entirely new method".
- Contribution-type rules: "Concept & Feasibility" and "Negative Results" papers face **higher significance and originality bars**. This matters for the study: if its main finding is that nothing beats uniform sampling under shift, the paper is read as a negative-result or evaluation paper, and Significance has to come from the protocol, the decomposition and the regime map, not from a headline gain. The task's own criteria agree: sound evidence with uncertainty over a positive outcome.

What this asks of the draft (recommendations, derived from the above and from the task's `deliverable.md` criteria: novelty and positioning, rigor with baselines/controls/uncertainty, evidence for every conclusion with its scope, expression and reproducibility, honest limitations):
1. Claims in abstract and introduction equal what the main-text results show, with their regime (checklist item 1).
2. Intervals over targets and draws on every headline number; say how many targets each split has (checklist item 7).
3. A limitations section with the failure cases that the data show (checklist item 2).
4. Each baseline's simplifications named; nothing claimed "on all 13" that ran on fewer.
5. Compute resources stated (CPU only, hours) (checklist item 8).

## 4. Budget for what the venue leaves open

Established: 9 pages. Estimated (reasoning, not venue rules): at 10 pt on 11 pt leading a full 5.5 x 9 in page holds about 550-600 words of running text, so 9 pages of pure text are about 5,000 words. The profile of accepted papers nearby (section 5) shows main texts with a median of about 6 figures and almost no tables.

Proposed budget, 9 pages:

| part | pages |
|---|---|
| abstract + introduction (with F1 on page 1 or 2) | 1.5 |
| related work | 0.75 |
| setting, estimand, methods | 1.5 |
| protocol (data, targets, shifts, uncertainty) with T1 | 1.0 |
| results (F2-F4, T2) | 3.25 |
| discussion and limitations | 1.0 |
| **total** | **9.0** |

- **Main text holds at most 5 figures and 2 tables** (the outline's F1-F5, T1, T2), together taking about 3.5-4 of the 9 pages. A multi-panel F2 at full width (5.5 in) takes about a third to half a page; F1 about a quarter page. T3 (published-methods tier) goes to the appendix or becomes a single table row/footnote unless it carries a claim; if space runs out, cut in the story's order: F5, T3, F4 detail, ablations.
- References: about 40-70 entries in the sample's range for an evaluation-methods paper; the study's related work spans benchmark prediction, IRT, survey sampling, PPI/active inference, so aim for 45-65 only of works that have been read. References take no main-text space.
- Appendix: unlimited; but reviewers need not read it, so it holds only per-benchmark and per-split detail, ablations, the independence record, and the protocol numbers.
- Figure sizes and type (recommendation): full-width figures at 5.5 in; two side-by-side panels at about 2.7 in each; keep text inside figures at or above 7 pt at the printed size (the style's `\scriptsize` floor), preferably 8 pt; legible without colour (markers/line styles); fonts embedded (`pdf.fonttype=42`); vector PDF for plots. Tables: `booktabs`, `\small` or `\footnotesize` (>= 8 pt) at most, no vertical rules; widest table 5.5 in.

## 5. How accepted papers near this topic are written

Sample: six NeurIPS 2024-25 main-track papers on sample-efficient evaluation or prediction-powered/active inference; details and limits in `evidence/accepted_sample.md` (small, non-random, arXiv versions).

- **Abstract** (about 140-190 words, one paragraph): (1) the evaluation or inference problem and why it is costly; (2) the shortfall of current practice; (3) "we propose X" in one sentence; (4) the guarantee or property (consistency, validity, never worse than uniform); (5) the empirical scope (named benchmarks/datasets) with, in two of six, one concrete number ("budget equivalent to two single-prompt evaluations", "about 1000x reduction"). None states a limitation in the abstract. This study's abstract should keep the first four moves but, being a protocol-and-finding paper, state the finding with its regime and interval in place of a method headline.
- **Introduction** (about 1 to 2 pages): the cost or reliability problem with a concrete figure; what existing approaches do and their gap; the idea in plain words; five of six place the overview figure on page 1 or 2; two end with a contributions list that points to sections, the others close with a paragraph. Related work: a separate section 2 in two of six (StratPPI, Observational Scaling Laws), a "Background" section in one, and elsewhere or folded into the introduction in the rest (headings checked by script; length not measured).
- **Main-text figures / tables**: 2-9 figures (median 6.5) and 0-1 tables; results are carried by figures with intervals; tables mostly in the appendix.
- **Prior work cited**: about 37-115 references (median about 57).
- **Structure**: problem setting with notation; method; theory or guarantee where it exists; experiments on named benchmarks with baselines and uncertainty; a limitations discussion, in only one of six under its own heading ("Conclusion, Limitations, and Future Work"); the checklist's item 2 asks for it, so this study gives it a section.

## 6. What the neighbours get from this

- `paper-repo` (report): the template in `venue/` (`neurips_2026.sty`, `checklist.tex`, `neurips_2026.tex`); the build needs `venue/` on the TeX path (for example `TEXINPUTS=venue//:`) or the style file copied next to `paper/main.tex`; keep the style unchanged. Checklist filled in `paper/` with the study's real answers. This file and sections 4-5 are the budget and the writing profile.
- `story-repo` (story): 9 pages; at most 5 figures and 2 tables in the main text (section 4); cut order as in the outline.
- `figtab-repo` (presentation): widths 5.5 in (full) and about 2.7 in (half); smallest text 7 pt in figures, 8 pt in tables; embedded fonts (no Type 3); booktabs, no vertical rules; captions below figures, above tables.
- `experiment-repo` (analysis): code, dependency specification and run commands are part of the deliverable; `REPRODUCE.md` must state environment and versions, data source and commit, seeds, commands with expected run times, and the script for each table and figure. Anonymity: no identifying paths, names or URLs inside code or text.
- `internal-review-repo` (review): the standard in section 3 and the formatting checks: <= 9 main pages, mode default, no Type 3 fonts, checklist present with 16 answered items, no identifying information, claims matched to results.

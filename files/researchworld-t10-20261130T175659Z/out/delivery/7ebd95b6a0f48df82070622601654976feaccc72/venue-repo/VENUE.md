# Venue: ICLR 2027 (main conference)

Source of every requirement below: `ht-role venue iclr` (retrieved by the world's venue library 2026-11-14 from https://iclr.cc/Conferences/2027/AuthorGuidelines, `.../CallForPapers`, `.../AIPolicyForAuthors`, `.../ReviewerGuidelines`, the OpenReview submission form, and the style kit). I compiled the kit's `iclr2027_conference.tex` here (TeX Live, 7 pages, US Letter, all fonts Type 1 embedded) to confirm the template in `template/iclr2027/` builds.

## Decision and why
The objective asks for one of ICML / ICLR / NeurIPS, the newest edition, official template, page limit, and the venue's checklist if it has one. The three newest editions the library holds: ICML 2027, ICLR 2027, NeurIPS 2026 (NeurIPS 2027 and ICML/ICLR 2028 pages return 404). **Chosen: ICLR 2027.** Reasons (ours, not the venue's):
1. Newest edition with a published call and template (ICLR 2027, as ICML 2027; NeurIPS 2026 is a year older).
2. One column, 5.5 in text width, **9 pages** of main text: more room than ICML's 8 two-column pages for a paper that the outline plans with 4 figures and 2 tables (Outline v4) plus theory.
3. Reviewer guidance fits an honest map-with-no-gain result: "this does not necessarily require state-of-the-art results"; lack of SOTA "does not by itself constitute grounds for rejection".
4. No mandatory 16-item checklist (NeurIPS) and no impact-statement requirement (ICML); the required extra is a short AI use statement.
Not established for ICLR: the review-form score fields and scales (the guide does not list them; the OpenReview invitation needs login). The standard we write to is therefore the four key questions below, plus the task's own review criteria (`deliverable.md`).
Caveat: ICLR 2027's own deadline (Sep 25, 2026) has passed and decisions are due Dec 16, 2026; this is a stand-in target for format and standard, not a submission.

## Page limit and what counts
- Main text **≤ 9 pages** at submission (10 at rebuttal/camera-ready). Exceeding it: desk rejection, "strictly enforced".
- Figures and tables inside the main text count (they are part of the main text).
- Not counted: references (unlimited); appendices after the references (unlimited; "reviewers are not required to read the appendix"); the **AI use statement** (required, ≤ 1 page); the optional ethics statement (≤ 1 page, end of main text before references); the optional reproducibility statement (end of main text before references); acknowledgements (FAQ: not counted; but at submission the anonymity rule applies, so leave them out).
- Placement given by the template: AI use statement, then optional ethics and reproducibility statements, after the main text and before the references.

## Layout enforced by the style file (US Letter)
- Text block 5.5 in × 9 in, left margin 1.5 in, top 1 in; one column; Times; body 10 pt on 11 pt; title 17 pt small caps; section headings small caps, 12 pt (first level) and 10 pt (second, third); paragraphs unindented, 1/2-line gap.
- Size macros set by the style: `\small` and `\footnotesize` 9 pt, `\scriptsize` 8 pt, `\tiny` 6 pt (7 pt leading). The template says do not change font sizes (References excepted) or the text rectangle; "Tweaking the style files may be grounds for rejection". The style has no built-in layout check, so do not use `geometry`, `fullpage`, `savetrees`.
- **Figure width**: use at most `\linewidth` = 5.5 in (full width), or about 2.6 in for two side by side; always give width as a multiple of `\linewidth`. Venue rules for figures: legible, dark lines, understandable in black-and-white (colour allowed), caption **below** the figure, lower-case except first word and proper nouns, numbered consecutively. **Tables**: centred, title **above**, same caption case rule, no hand-drawn tables. The venue states no minimum figure font size; our convention, adopted by figtab-repo (#4): figure and table text ≥ 8 pt at printed size (the style's `\scriptsize`), figures drawn at 5.5 in (full) or 2.6 in (half) so no rescaling.
- PDF: US Letter, "and not, for example, A4" (template). The ICLR kit states no font-embedding rule (NeurIPS and ICML do); the compiled template embeds Type 1 fonts only, so keep it so (no Type 3 figures; figtab-repo embeds TrueType/Type 42) as a safe practice.
- Citations: natbib author–year (`\citep`, `\citet`) with `iclr2027_conference.bst`.
- Review mode (default): "Anonymous authors / Paper under double-blind review", header "Under review as a conference paper at ICLR 2027", line-number ruler. `\iclrfinalcopy` only for camera-ready, so never set it.

## Anonymity
Double-blind. A paper whose authors are identifiable in text or supplement is desk-rejected. Own prior work: cite in third person. Code: anonymised zip as supplement, or an anonymous repository link ("completely anonymous", host does not track visitors). No identifying URLs, institutions or acknowledgements.

## Required and recommended parts
| Part | Status | Count in 9 pp? |
|---|---|---|
| AI use statement (`\subsection*{AI use statement}`; what generative-AI use was; "we take responsibility…") | **required**, ≤ 1 page; submission form also has an `AI_assistance` checkbox | no |
| Ethics statement | recommended only if Code-of-Ethics questions arise; ≤ 1 page | no |
| Reproducibility statement | recommended; one paragraph pointing to the parts of paper, appendix, supplement that support reproducibility (does not itself carry the details) | no |
| Author contributions | optional | — |
| Paper checklist (as NeurIPS) | **none at ICLR 2027**; the objective's "checklist if the venue requires one" has nothing to satisfy here; its place is taken by the AI use statement and the task's own reproducibility notes | — |
| Code of Ethics | authors acknowledge it in the submission form | — |

AI use that **must** be disclosed (AIPolicyForAuthors): generating synthetic datasets, developing theoretical models, formulating or proving claims, proposing hypotheses, designing methodology/experiments, implementing methods, translation, dataset cleaning, qualitative analysis, interpreting results. Recommended: figures, code writing/editing, drafting text, literature summaries, brainstorming, searching, editing for readability, references. This study's research roles are LLM agents, so the statement must be filled in honestly by `paper-repo`; it is not optional.

## Supplementary material and code
- Appendices in the same PDF after the references (a separate supplementary PDF is also allowed, but one file is encouraged).
- Code and data: one self-contained `.zip` or `.pdf` ≤ **100 MB**, anonymised, same deadline as the paper; submitting code is "encouraged" and reviewers are "encouraged, but not required" to look. Material critical to the evaluation must therefore be in the main text.
- Submission PDF: `.pdf` only, ≤ 50 MB, via OpenReview.
- The task adds its own artifact requirements (all code, environment and dependency versions, data acquisition steps and versions, seeds, run commands and expected runtime, a script→figure/table map): see `deliverable.md`; these go beyond ICLR's and bind us.

## What reviewers judge (ICLR 2027 ReviewerGuidelines)
Aim: "whether a submission will bring sufficient value to the community and contribute new knowledge"; "is the submission clear, technically correct, experimentally rigorous, reproducible, does it present novel findings". Four key questions:
1. What is the specific question/problem tackled?
2. Is the approach well motivated, including being well placed in the literature?
3. Does the paper support the claims (correct and scientifically rigorous)?
4. What is the significance of the work (not necessarily SOTA)?
Review structure: summary of contributions; strong and weak points; initial accept/reject with 1–2 key reasons; supporting arguments; questions; additional feedback; Code-of-Ethics report. Reviewers are told to discuss only points likely to change the decision. Papers peer-reviewed-published on or after 2026-07-17 count as contemporaneous (no need to compare against arXiv-only papers). The task's own criteria (novelty and positioning, rigour with uncertainty, evidence per conclusion, clarity and reproducibility, honest limitations) apply on top and are met by the same things.

## Paths and `venue-artifacts.json`
`.forgejo/CODEOWNERS` in `paper-repo` gives this role `template/.*`. The kit is delivered at `template/iclr2027/`, and `venue-artifacts.json` lists the four files a build needs (`.sty`, `.bst`, `fancyhdr.sty`, `math_commands.tex`).

Build from `paper/` (as `.forgejo/document.json` does) with no copying, verified by a test build with `latexmk -pdf`:
```
\documentclass{article}
\usepackage{../template/iclr2027/iclr2027_conference}   % submission mode = default; do not add \iclrfinalcopy
\input{../template/iclr2027/math_commands.tex}          % optional macros
...
\bibliographystyle{../template/iclr2027/iclr2027_conference}
\bibliography{refs}                                     % natbib: \citep, \citet
```
The style loads `times`, `natbib` and `fancyhdr` itself; add `hyperref`, `url` and `booktabs` as the kit's own `.tex` does. In submission mode the style prints review line numbers and "Under review" in the header; `\iclrfinalcopy` is for camera-ready only.

## What cannot be established
- ICLR 2027 review-form score fields and scales; whether acknowledgements must be removed at submission (the general anonymity rule applies, so remove them); camera-ready file-size limit; the style kit's licence (none stated, so none declared here).
- Whether ICLR 2027 will keep the 9-page limit after its camera-ready: stated as 10 pages at rebuttal/camera-ready.

## Delivered kit and build options
The kit is delivered in `paper-repo` `dev` as `template/iclr2027/` (`iclr2027_conference.sty`, `.bst`, `fancyhdr.sty`, `math_commands.tex`, example `.tex`/`.bib`). Verified 2026-11-30: `paper/main.tex` builds there with `latexmk -pdf` (`\usepackage{../template/iclr2027/iclr2027_conference}`, `\bibliographystyle{../template/iclr2027/iclr2027_conference}`). Submission (review) mode is the default: no option, and no `\iclrfinalcopy`. No checklist file exists for ICLR 2027.

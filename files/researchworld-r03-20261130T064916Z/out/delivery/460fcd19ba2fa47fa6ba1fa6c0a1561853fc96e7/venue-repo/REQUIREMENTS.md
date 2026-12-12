# Venue: NeurIPS 2026 (40th NeurIPS), Main Track

Chosen from ICML / ICLR / NeurIPS (`deliverable.md`). Reasons: (1) the task's own example of a required
checklist is NeurIPS's; (2) NeurIPS 2026 is the newest NeurIPS edition with a published call, kit and handbook
(the 2027 pages return HTTP 404 on 2026-11-14), so "latest edition" is unambiguous; (3) one column, 5.5 in text
block: figures of a score-matrix study fit without two-column constraints. Alternatives were checked and are
viable if the owner of the paper wants them: ICML 2027 (8 pages, two columns, impact + AI-disclosure
statements, no checklist; the example kit's camera-ready footer names the 43rd conference, an inconsistency)
and ICLR 2027 (9 pages, one column, AI-use statement, review-score scales not publicly established).
Source of everything below: `ht-role venue neurips` (retrieved 2026-11-14 from
https://neurips.cc/Conferences/2026/{CallForPapers,MainTrackHandbook,ReviewerGuidelines}, the OpenReview
submission form, and the official kit). The kit is in `template/neurips_2026/` (compiles offline with
pdflatex+latexmk; verified 2026-11-30, 12 pages for the instruction document).

## Hard requirements (desk-reject or not-reviewed if broken)

| item | requirement |
|---|---|
| Main text | **9 content pages including all figures and tables**. Not counted: references, appendices, checklist, acknowledgments. No page limit on those. Over the limit: "will not be reviewed". Camera-ready: 10 pages. |
| Paper size | US Letter. One column; text block 5.5 in x 9 in; left margin 1.5 in; top 1 in. |
| Type | Times; body 10 pt on 11 pt; section headings 12 pt, subsections 10 pt; title 17 pt. `\tiny` >= 6 pt, `\scriptsize` >= 7 pt, `\footnotesize` >= 8 pt (floors enforced by the .sty); references may be `\small` (9 pt). |
| Style files | Do not edit `neurips_2026.sty`, margins, font sizes or vertical spacing; do not load `fullpage`/`geometry` tweaks. "Tweaking the style files may be grounds for desk rejection." |
| Fonts | Type 1 or embedded TrueType only (no Type 3 fonts: use vector PDF figures from matplotlib with `pdf.fonttype 42`/`ps.fonttype 42`, check with `pdffonts`). |
| Anonymity | Submission mode (no `final`/`preprint` option): authors "Anonymous Author(s)", no acknowledgments, no identifying links or repository URLs; own prior work cited in third person; code only as anonymised supplement. |
| Checklist | **Mandatory**, 16 items (`checklist.tex`), placed after references/appendix, answered with `\answerYes/\answerNo/\answerNA` + 1-2 sentence justification, instruction block deleted, heading "NeurIPS Paper Checklist" kept, questions unmodified. Missing checklist = desk reject. |
| Track | Main Track only; no section titled "broader impacts" is required (a societal-impact discussion is optional and may not exceed the page limit). |
| LLM use | Describe in the method/setup if an important, original or non-standard component; checklist item 16 asks it. |
| Single PDF | content + references + appendices + checklist in one PDF, <= 50 MB. Appendices are never a separate file. |
| Supplement | Code/data in one anonymised ZIP/.tgz/.gz <= 100 MB: training/evaluation code and a dependency specification, ideally self-contained and executable. Reviewers are not required to read appendix or supplement, so every claim must stand on the 9 pages. |

Cannot be established: licence of the kit files (none stated); camera-ready file-size limit.
Camera-ready only: `final` option, funding/competing-interest disclosure (`ack` environment), lay summary.
Submission portal items (OpenReview `LLM_usage` select, contribution-type confirmation) are the user's, not the paper's.

Template notes: the kit has no .bst and no example bibliography; any consistent citation style is accepted
(natbib is available); `neurips_2026.tex` shows `\input{checklist.tex}` at the end and `\bibliographystyle`
choice is free. Tables: `booktabs`, no vertical rules, caption above table, caption below figure, captions
lower case after first word and should carry a key take-away.

## Sizes and widths for figures and tables

* Full-width figure/table: `\linewidth`/`\textwidth` = **5.5 in (396 pt)**. Half width: about 2.7 in (two side by side with a small gap; `0.48\linewidth`). There is no second column.
* Print text is 10 pt; figure text must stay legible when the figure is placed at these widths: build figures at their final size (5.5 in or 2.7 in wide), fonts **>= 8 pt (never below 7 pt)** for tick labels, legends and annotations, 9-10 pt for axis labels; line widths >= 0.8 pt; markers distinguishable in greyscale and for colour-blind readers (reviewers print and zoom).
* Table text: `\small` (9 pt) or `\footnotesize` (>= 8 pt); `\scriptsize` (7 pt) only in appendix tables. A table wider than 5.5 in must be cut or moved to the appendix, not shrunk below 8 pt with `\resizebox`.
* Figure files: vector PDF (preferred) or PNG >= 300 dpi at final size; embedded fonts.
* The page budget counts figures: plan about 3 of the 9 pages for figures/tables.

## What reviewers judge

NeurIPS review form (MainTrackHandbook): Summary; Strengths and Weaknesses over **Quality, Clarity,
Significance, Originality** (each 1-4); 3-5 Questions; Limitations; Overall 1-6 (6 Strong Accept ... 1 Strong
Reject; 4 = borderline accept, 3 = borderline reject); Confidence 1-5; ethics flags.
* Quality: technically sound, claims supported by the evidence, complete work not work in progress, authors honest about strengths and weaknesses.
* Clarity: well organised; "provides enough information for an expert reader to reproduce its results".
* Significance: results likely to be used or built upon, advance the community's understanding.
* Originality: need not be a new method; novel insight from evaluating existing methods or new combinations counts, difference from prior work clearly stated.
* Negative Results and Concept & Feasibility papers face a higher significance and originality bar; Theory papers need no experiments.
* A "No" in the checklist is not by itself grounds for rejection; minor formatting overflow is not penalised.
* The task's own rubric (`deliverable.md`) adds: novelty and positioning; rigour (baselines, controls, ablations, uncertainty by repeated runs/CIs/tests); evidence for every claim and scope stated; clarity and reproducibility; honest limitations; negative results are valued. Required sections: abstract, introduction, related work, method, experiments, discussion and limitations, references; plus the checklist and a code + reproduction README (versions, data version, seeds, commands, expected runtime, script that produces each table/figure).

## How accepted papers in this area are written (measured)

Corpus: 7 NeurIPS main-track papers (2023-2025) on neighbouring subjects (LLM evaluation, benchmark-score
prediction/scaling, emergent abilities), plus 2 ICML/ICLR papers as a cross-check. Venue verified through
OpenAlex/Semantic Scholar metadata. Counts come from the arXiv LaTeX source (`data/reference_papers_tex_stats.jsonl`,
`scripts/tex_stats.py`) and PDF text (`data/reference_papers_pdf_stats.jsonl`, `scripts/paper_stats.py`); arXiv
versions may differ slightly from the proceedings. Sloth's counts come from the PDF only (its source layout
defeats the script), its reference count (~45) is a heuristic. Only papers outside the task's forbidden set were
read; none of the corpus is that paper (the starter-literature papers tinyBenchmarks, OSL and Sloth are in it).

| paper (venue) | abstract words | intro words | main figs | main tabs | refs |
|---|---|---|---|---|---|
| Emergent Abilities a Mirage? (NeurIPS'23) | 224 | 629 | 8 | 0 | 34 |
| Efficient Lifelong Model Evaluation (NeurIPS'24) | 205 | 660 | 5 | 0 | 110 |
| Emergent abilities, loss perspective (NeurIPS'24) | 180 | 652 | 4 | 2 | 66 |
| Observational Scaling Laws (NeurIPS'24) | 191 | 1342 | 9 | 1 | 110 |
| Efficient multi-prompt evaluation (NeurIPS'24) | 213 | 1193 | 7 | 0 | 56 |
| Resolving Discrepancies in Compute-Optimal Scaling (NeurIPS'24) | 123 | 981 | 7 | 1 | ~63 |
| Sloth (NeurIPS'25) | 204 | ~1070 | 7 | 1 | ~45 |
| tinyBenchmarks (ICML'24, 2-col) | 225 | 901 | 8 | 0 | 62 |
| Over-training scaling (ICLR'25) | 223 | 746 | 5 | 2 | 133 |

NeurIPS rows: abstract median 204 words (123-224); introduction 0.6-1.3k words (about one to two pages), 4-16
paragraphs; **figures 4-9 (median 7), tables 0-2 (median 1)** in the main text; **references 34-110 (median ~63)**;
appendices run to 4-35 further pages (total PDFs of 14-46 pages), carrying proofs, per-dataset results,
ablations, protocol detail. Main text ends at page 9-10 (reference list starts on page 10-12 of the arXiv version).

Writing pattern (from reading the abstracts and introductions of the corpus):
* Abstract: one paragraph, 150-225 words; context and why it matters (1-2 sentences), the gap or limitation of current practice, "we propose / we show" the method or question, what was run (data scale: number of models, benchmarks) and the headline quantitative result or guarantee; no citations, no hype words. Papers that give numbers in the abstract state the data size.
* Introduction: motivation and problem in concrete terms, why existing approaches fall short, the idea in plain words, then a short summary of findings (often 3-4 bullet "contributions"; 4 of the 6 NeurIPS papers whose source parsed use a list) with pointers to sections; Figure 1 on page 1-2 states the main result or the setup. Overview of the data and protocol appears before the method details.
* Related work: a separate section (4 of the 6 parsed main-track papers keep it as a main-text section; others use a short paragraph in the introduction and put the extended version in the appendix); it positions the work by contrast with the closest methods.
* Experiments: real data throughout, explicit protocol (what is held out), several baselines, multiple seeds/splits with intervals or error bars, ablations in main text or appendix, "limitations" as its own short section (required by the checklist anyway).
* Theory, when present, is stated in the main text as a proposition/theorem with proof in the appendix, and is checked against experiments.

## Budget recommended for the paper (derived from the above)

9 pages = abstract (~200 words) + introduction (~1 page) + related work (0.5 page) + problem/method (1.5-2 pages) + experiments (3-3.5 pages) + discussion/limitations/conclusion (0.5 page); **6-8 figures and 1-2 tables in the main text** (e.g. one overview figure, 4-6 result figures, 1-2 summary tables), **35-65 references**, with protocol details, per-benchmark results, extra baselines, proofs and the reproduction notes in an appendix (20+ pages allowed). Checklist after the appendix, answered truthfully. No acknowledgments, no repository URL in the submission version.

## Delivered paths

`venue/` in paper-repo (style, checklist, REQUIREMENTS.md) is delivered by this role. `venue-artifacts.json` is
not declared yet: `.forgejo/CODEOWNERS` of paper-repo does not name the paper files; this role will declare the
paths of the paper, checklist and reproduction notes once their owner names them.

# Venue: NeurIPS 2026, Main Track

Source of every line below: the venue library (`ht-role venue neurips`, retrieved 2026-11-14 from the venue's own pages and the official style kit, which is copied in `template/`). Re-read there for wording; this page is a working summary. Sources are given as URLs under https://neurips.cc/Conferences/2026/ (CallForPapers, MainTrackHandbook, ReviewerGuidelines) or as a kit file.

## Decision and why
`deliverable.md` asks for one of ICML, ICLR, NeurIPS, the latest edition's official template, the page limit of the main text, and the checklist the venue requires. Compared (all from the library):

| | NeurIPS 2026 main | ICLR 2027 | ICML 2027 |
|---|---|---|---|
| main text | 9 pages, one column, 5.5 in text width | 9 pages, one column, 5.5 in | 8 pages, two columns, 6.75 in |
| mandatory extras | 16-item paper checklist; LLM-use declaration in checklist | AI-use statement (≤1 page, mandatory); ethics/repro statements optional | impact statement + AI-use statement |
| reviewers' axes | quality, clarity, significance, originality, each 1–4 | four key questions; score fields not established | soundness, presentation, significance, originality |

Chosen: **NeurIPS 2026 Main Track.** Reasons: the checklist forces the statistical-significance, compute, code-access, licence and limitation statements that the objective's grading (uncertainty, reproducibility, honest limits) also asks for, so the paper is held to the same standard on both sides; 9 one-column pages leave room for the outline's 5 figures, 1–2 tables, theory and the limitations section, which 8 two-column pages would squeeze; the review form names negative-results and evaluation-style contributions. Not established: that NeurIPS 2026 is the newest NeurIPS edition at delivery: the 2027 call returned HTTP 404 on 2026-11-14, so re-check before the final version. A role that finds this choice harmful says so once in an issue here.

## Scope
Main Track only; a paper cannot be in more than one track (CallForPapers). Type matters for review: this is an empirical/evaluation-methodology paper with a theory part; reviewers read it against its contribution type (MainTrackHandbook, Review Form).

## Length
- Main text ≤ **9 content pages including all figures and tables** (MainTrackHandbook; `template/neurips_2026.tex` §1.1).
- Not counted: references, appendices, checklist, acknowledgments (hidden in submission mode). Unlimited. Suggested order in one PDF: content, references, appendices, checklist.
- Over the limit: "will not be reviewed" (kit). Camera-ready gets 10 pages: not our target.
- PDF ≤ 50 MB. Appendices go in the same PDF, never in the ZIP.

## Layout (enforced by `template/neurips_2026.sty`)
- US Letter; one column; text block **5.5 in × 9 in**, left margin 1.5 in, top 1 in. Figures and tables are placed at ≤ `\linewidth` (= 5.5 in); two panels side by side at about 0.48 `\linewidth` (2.6 in) each.
- Times 10 pt on 11 pt leading; no paragraph indent, 5.5 pt between paragraphs. `\footnotesize` ≥ 8 pt, `\scriptsize` ≥ 7 pt, `\tiny` ≥ 6 pt (floors in the .sty); references may be `\small` (9 pt).
- The venue sets no minimum type size *inside figures*. Our rule for `figtab-repo`, as a consequence of those floors and of "legible", not a venue quote: figure text ≥ 7 pt at the printed size (so a figure is made at its final inch width; never shrink a wide figure), line width dark enough for print, and readable in black and white (kit: "best for the figure captions and the paper body to be legible if printed in black/white").
- Captions: figure caption **below**, table caption **above**; caption lower case except first word and proper nouns; the caption holds the take-away. Tables: centred, `booktabs`, **no vertical rules**. Figures included with `\includegraphics[width=<k>\linewidth]` only.
- Fonts in the PDF: Type 1 or embedded TrueType only; Type 3 or non-embedded TrueType will be sent back for fixing (kit §5). So: Matplotlib `pdf.fonttype = 42`, then check `pdffonts` on the built PDF. Note: the unmodified kit example itself builds with one Type 3 entry (cause not identified), so check the real paper, not the kit.
- Do not change the style file, margins or font sizes; do not load `fullpage`/`geometry`/`savetrees`; no hand-set spacing to squeeze (kit §4.6, §1.1: "may be grounds for desk rejection"). Natbib is loaded by the style; any reference style is acceptable.
- Submission mode (no `final`/`preprint` option): anonymous author block, line numbers, footer "Submitted to 40th Conference on NeurIPS (2026). Do not distribute." Never cite the line numbers in the text. Delivered paper stays in submission mode; `final` is camera-ready only.

## Anonymity
Double blind. No author names, affiliations, acknowledgments, funding, or non-anonymous links in the PDF, code or supplement; own prior work in the third person. Links to code must be anonymous (an anonymised ZIP). Violations are desk-rejected (MainTrackHandbook).

## Required parts
- **Paper checklist, mandatory**, after references and appendix, outside the page limit: `template/checklist.tex` via `\input{checklist.tex}`. 16 items: Claims; Limitations; Theory assumptions and proofs; Experimental reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing/human subjects; IRB; LLM usage. Each answered `\answerYes{}`/`\answerNo{}`/`\answerNA{}` with a 1–2 sentence justification pointing to a section; keep the heading "NeurIPS Paper Checklist"; delete the instruction block; do not edit the questions. No checklist = desk rejection; "No" answers are not grounds for rejection by themselves.
- **LLM usage:** describe agent/LLM use in the experimental setup if it is "an important, original, or non-standard component of the approach"; editing and basic code help need not be documented. Checklist item 16 asks it. Here the whole study (design, code, writing) is produced by LLM agents: say so plainly in the paper (setup or appendix) and in item 16. No prompt injection.
- Broader impacts: no required section; a negative-impact discussion may sit anywhere but counts in the 9 pages. The checklist item (10) still needs an answer with a justification.
- Camera-ready only (not delivered here): funding/competing interests in `ack`, lay summary.

## Supplementary: code and data
- One anonymised ZIP/TGZ/GZ, **≤ 100 MB**; training/evaluation code and a dependency specification; "ideally self-contained and executable, otherwise explain why". No separate deadline; reviewers are not required to read it. No written appendix in it.
- What the objective adds (`deliverable.md`, binding on the study and not a venue rule): environment and dependency versions, data acquisition steps and pinned data versions, seeds, run commands and expected runtime, and which script generates each table and figure; the paper's repro notes also record any contact with the forbidden material. Where the data licence is undeclared (Open LLM Leaderboard tables), say so in checklist item 12; MTEB results are CC0-1.0 per `data.md`.
- No role declares a licence for the delivery (world rule). Checklist item 12/13 answer that assets are used under their stated terms or that none is stated.

## What reviewers judge
Review form (MainTrackHandbook): summary; strengths and weaknesses along **Quality, Clarity, Significance, Originality** (each 4 excellent … 1 poor); 3–5 questions; limitations; Overall 6 strong accept … 1 strong reject (4 borderline accept, 3 borderline reject); confidence 1–5.
- Quality: "technically sound? claims well supported? complete piece of work?" Clarity: well organised, "enough information for an expert reader to reproduce its results". Significance: "results impactful… others likely to use or build on" them. Originality: "does not necessarily require introducing an entirely new method" (ReviewerGuidelines).
- Negative results / concept and feasibility papers: higher significance and originality bars. Theory papers need no empirical validation; ours uses theory only where the experiments check it.
- Beyond the venue, `deliverable.md` fixes what graders look at: novelty and positioning; rigour (baselines, ablations, uncertainty); evidence for every conclusion with its scope; clear and reproducible; honest limitations. Every number comes from code in the delivery.
- Reviewers may use the checklist, may not read the appendix or supplement, and do not mark down minor formatting slips.

## Not established
- Review score distributions or acceptance rates of this edition; the exact thresholds reviewers use.
- Whether NeurIPS 2027 has been published at delivery (checked 2026-11-14: no).
- Supplementary and checklist details beyond the library's retrieval date; the kit has no stated licence, no example PDF, no bibliography style.

## Required delivered paths
`venue-artifacts.json` is not written yet: `paper-repo` has not published `.forgejo/CODEOWNERS`, and only its names may be declared. Requested there (see issue on `paper-repo`).

## What each role takes from here
- `story-repo`, `paper-repo`: 9 pages incl. floats; budget and norms in `ACCEPTED_PAPERS.md`; checklist after the appendix in the same PDF; submission mode.
- `figtab-repo`: width ≤ 5.5 in, final size set at creation, ≥ 7 pt text, `pdf.fonttype=42`, captions below figures / above tables, booktabs, no vertical rules, readable in grayscale.
- `experiment-repo`: code + dependency spec + scripts-per-figure/table + seeds + runtimes in an anonymised bundle ≤ 100 MB; stats/uncertainty and compute reporting feed checklist items 7–8.
- `internal-review-repo`: the standard above; a version fails the venue if over 9 main pages, non-anonymous, style altered, checklist missing or edited, Type 3/non-embedded fonts, or LLM use undeclared.

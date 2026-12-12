# Venue record — NeurIPS 2026 Main Track (chosen)

Written by `venue-repo`. Sources are the library of the research world (`ht-role venue neurips`, retrieved by the library 2026-11-14) and the official kit; each line below names its source. Measured numbers come from `corpus/` (script, sample and measurements are in this repository). Nothing here describes what the task needs; that is in `Research objective` (`venue-repo`#1).

## 1. Choice and why

The objective lets the study pick ICML, ICLR or NeurIPS (latest edition each, official template, page limit, checklist if the venue has one). Held by the library: ICML 2027, ICLR 2027, NeurIPS 2026 (the NeurIPS 2027 call returns HTTP 404 on 2026-11-14).

| | NeurIPS 2026 main | ICLR 2027 | ICML 2027 |
|---|---|---|---|
| main text | 9 pages, one column, 5.5 in text width | 9 pages, one column, 5.5 in | 8 pages, **two columns**, 6.75 in |
| mandatory checklist | **yes** (16 items; no checklist → desk reject) | no (AI-use statement instead) | no (impact + AI-disclosure statements) |
| review axes | Quality, Clarity, Significance, Originality | clarity, correctness, rigour, novelty, significance | Soundness, Presentation, Significance, Originality |
| review-form scores | stated | **could not be established** (OpenReview form not public) | stated |
| state of the edition | CFP closed (deadline passed May 2026) | under review, decisions 2026-12-16 | submission opens 2027-01-08; CFP says process updates "by late November" |

**Recommendation: NeurIPS 2026 Main Track.** Reasons: (a) `deliverable.md` asks for "the checklist the venue requires, e.g. NeurIPS's paper checklist": only NeurIPS has one, and its items (limitations, statistical significance, compute, licences of existing assets, human-subject data, LLM use, safeguards) are exactly the facts this study must state; (b) nine one-column pages hold the Outline's float-heavy story better than eight two-column pages; (c) its four review axes match the evidence standard of `deliverable.md` (novelty and positioning, rigour with uncertainty, sufficient evidence, clarity, limitations). Caveat: its deadlines have passed, so this is a format and standard to write to, not a submission; ICLR 2027 is the fallback with the same 9-page one-column limit (its requirements are in the library output, not repeated here). The Main Track is the track; Evaluations & Datasets and Position tracks have separate calls, and a paper cannot be in two tracks (CFP).

## 2. What NeurIPS 2026 requires

### Length (https://neurips.cc/Conferences/2026/MainTrackHandbook; `template/neurips_2026.tex` §1.1)
- Main text: **9 content pages including all figures and tables**. Not counted: references, acknowledgments, optional technical appendices, the paper checklist. "Papers that exceed the page limit will not be reviewed"; style or page-limit violations may be desk rejected. Camera-ready: one extra page (10).
- No page limit for references, appendices or checklist. Appendices go in the same PDF after the references ("do not upload a separate PDF file for the appendix"); the paper must stand alone without them; reviewers need not read supplementary material.
- A discussion of negative societal impact may go anywhere but counts against the page limit if inside the main text. No section titled "broader impacts" is required.

### Layout enforced by `neurips_2026.sty`
- US Letter. One column. Text block 5.5 in × 9 in; left margin 1.5 in; top 1 in. Times 10 pt on 11 pt; paragraphs unindented, 5.5 pt apart.
- Headings: first level 12 pt, second and third level 10 pt. Title 17 pt. Abstract: one paragraph, indented 0.5 in each side, 10 pt, word "Abstract" centred bold 12 pt.
- **Type-size floors** (sty): `\tiny` ≥ 6 pt, `\scriptsize` ≥ 7 pt, `\footnotesize` ≥ 8 pt (the style sets it to 8/9.5), `\small` 9 pt. References may use `\small` (9 pt).
- **Figures and tables placed at 5.5 in = `\linewidth`** (the only width the style allows; wider floats run into the margin). The kit says to specify figure width as a multiple of `\linewidth`. Captions: figure caption below, table caption above; captions lower case except first word and proper nouns; the kit's captions say to "explain what the figure shows and add a key take-away message". Tables: `booktabs`, no vertical rules. Figures should stay legible in black and white.
- Do not alter the style, margins or font sizes ("may be grounds for desk rejection"); `fullpage` triggers a warning. Fonts: Type 1 or embedded TrueType only (no Type 3).
- Submission mode (no `final`, no `preprint` option): author block is "Anonymous Author(s)", line numbers are drawn, `ack` is hidden, footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute." Do not refer to the line numbers in the text. `final` only for the camera-ready.
- Citation style is free if consistent (natbib is loaded by default; the kit has no `.bst`).

### Anonymity (Handbook)
All submitted material, supplementary code included, is anonymous; own work is cited in the third person; links must allow anonymous browsing; no acknowledgments at submission. Non-anonymous preprints are allowed.

### Required parts
- **Paper checklist, mandatory** (`template/checklist.tex`): after references and appendix, not counted in pages; each of 16 items answered `\answerYes`, `\answerNo` or `\answerNA` with a 1–2 sentence justification; questions not modified, instruction block deleted, heading "NeurIPS Paper Checklist" kept. Items: 1 Claims; 2 Limitations; 3 Theory assumptions and proofs; 4 Experimental result reproducibility; 5 Open access to data and code; 6 Experimental setting/details; 7 Statistical significance; 8 Compute resources; 9 Code of ethics; 10 Broader impacts; 11 Safeguards; 12 Licences for existing assets; 13 New assets; 14 Crowdsourcing and human subjects; 15 IRB; 16 Declaration of LLM usage. Answering "No" is "typically not grounds for rejection" (reviewer FAQ).
- **LLM use**: must be described in the experimental setup "if it is an important, original, or non-standard component of the approach"; spell/grammar/editing aid and basic code assistance need not be documented; checklist item 16 asks the same. `deliverable.md` separately requires disclosure of LLM assistance in the paper: this study states it in the paper and in item 16.
- Camera-ready only (not for this delivery): funding/competing-interests disclosure, lay summary.
- Supplementary: code and data as **one anonymised ZIP ≤ 100 MB** (`.zip`/`.tgz`/`.gz`), no written appendix inside it; code should be self-contained with a dependency specification. Raw datasets are not shipped (`deliverable.md`/`data.md`: data stays in `data/`, outside the repository and the paper).
- Submission file: one PDF (content, references, appendices, checklist), ≤ 50 MB, via OpenReview.

### What reviewers judge (Review Form and Reviewer Guidelines)
Summary; strengths and weaknesses on **Quality** ("technically sound? claims well supported? complete piece of work?"), **Clarity** ("enough information for an expert reader to reproduce"), **Significance** ("results impactful... others likely to build on them?"), **Originality** ("does not necessarily require introducing an entirely new method"), each rated 1–4; ideally 3–5 questions; limitations; overall 1–6 (6 Strong Accept … 1 Strong Reject); confidence 1–5. Negative-results and concept papers face higher significance/originality bars. Formatting concerns are listed separately and must not lower the score.

### Not established
- The kit has no example PDF and no bibliography style; none of its files states a licence.
- Whether NeurIPS 2027 will change any of this: the 2027 pages did not exist on 2026-11-14.

## 3. Budget the venue leaves open

Derived from `corpus/`: 37 accepted papers of NeurIPS 2024 (20) and 2025 (17) main track on the evaluation, ranking and statistical-reliability of models (pairwise comparison, Elo, LLM-as-judge, benchmark reliability, prediction-powered evaluation). Selected by title keyword from the official proceedings index, not randomly; the main-track listing, camera-ready PDFs (up to 10 pages), pages counted by text extraction. Counting is heuristic (`corpus/analyze.py`); where a count is a bound, it is said so. This is a planning estimate from a sample, not a venue rule.

| quantity (main text, before the references) | min | 25 % | median | 75 % | max |
|---|---|---|---|---|---|
| figures | 1 | 3 | 4 | 6 | 8 |
| tables (caption lines found) | 0 | 0 | 1 | 2 | 4 |
| figures + tables (upper bound) | 1 | 5 | 5 | 7 | 9 |
| abstract words | 78 | 159 | 180 | 209 | 385 |
| introduction words | 236 | 712 | 876 | 1055 | 2085 |
| references (numbered-style papers only, exact; n = 24) | 30 | 44 | 56 | 67 | 110 |
| total PDF pages (main + refs + appendix + checklist) | 19 | 27 | 32 | 36 | 69 |

Of the 37: references begin on page 11 (27), 10 (9) or 12 (1), consistent with the 10-page camera-ready; all 37 carry the checklist; 78 % have a "Related Work" heading, 35 % a separate "Limitations" heading (limitations otherwise sit in the discussion or the checklist); 54 % of abstracts contain a number; 64 % of introductions use the word "contribution"; 44 % of introductions point to Figure 1.

**Budget to write to (for `story-repo`, `presentation`, `report`):**
- Main text 9 pages: at most **5 figures + 2 tables** in the main body (7 floats, close to the 75th percentile; the sample's most float-heavy paper has 9), with floats taking no more than about 3.5 of the 9 pages. The Outline's list is 7 figures + 3 tables = 10: the cut order it already names holds (Fig 7, Fig 1's second panel, Table 3 to the appendix; Fig 2 may shrink to one multi-panel figure). A multi-panel figure counts as one figure in the sample, but it takes the page space of its panels.
- Appendix: no limit; the sample's whole PDFs run to 32 pages at the median (checklist about six pages of that). Aim for 10–20 pages, each result in the main text standing without it.
- References: 45–70 entries (interquartile range of the sample), all verified.
- Abstract: one paragraph, 150–220 words, with the main finding stated with its condition and, as 54 % do, a number. Introduction about 700–1050 words (about one to one and a half pages).

## 4. How accepted papers of this kind are written

From the 37 papers and a close read of four (the abstracts and openings of an Elo-reliability paper, a benchmark signal-and-noise paper, an error-consistency bootstrap paper, a prediction-powered ranking paper; not copied):
- **Abstract**: field context in one or two sentences, then the specific gap stated as something unknown or unmeasured ("remains relatively unexplored", "practitioners cannot currently measure…"), then "we" plus what is done, then the findings with their conditions (one states plainly that "many reported differences… are statistically insignificant"), then the practical consequence or guideline. Results that are mixed or negative appear in the abstract.
- **Introduction**: opens on why evaluating models is hard, with a dense run of citations; narrows to the paradigm studied (pairwise "A vs B" comparison, Elo/Bradley–Terry); states the gap; lists the contributions; a schematic Figure 1 on page 2 carries the one idea (in 44 % of the sample), built to show the key phenomenon, not decoration.
- **Body**: related work as its own section (78 %); a setup/preliminaries section before the method; experiments organised by question; limitations stated explicitly (a heading in 35 %, otherwise in discussion and the checklist).
- **Evaluation-methodology papers report uncertainty** (bootstrap intervals, significance tests, replicate spread) and say what the intervals cover; this is what Quality and Clarity are scored on for the type.

## 5. Handoffs and open points
- `experiment-repo`: code/data requirements are in §2 (self-contained code with dependency spec; anonymised ≤ 100 MB zip; data not shipped). Checklist items 4–8 and 12 need facts only it holds (versions, seeds, runtime, CPUs, licences per dataset; potsawee data states no licence).
- `figtab-repo`: width 5.5 in (`\linewidth`); text inside a figure no smaller than 7 pt at placed size (this is this record's recommendation, matching the style's `\scriptsize` floor for typeset text; the venue states no rule for text inside images; 8 pt where possible); captions with a take-away; B/W-legible; no vertical rules in tables.
- `paper-repo`: use `template/neurips/` (copied to `venue/template/neurips/` in the delivery root); compile in submission mode; keep the checklist heading and questions verbatim; include the AI-use disclosure.
- `story-repo`: the budget is in §3.

## 6. Independence log
No page naming or discussing the paper forbidden by the objective was searched, opened or read. The corpus used the official proceedings index and PDFs only; two papers on Elo reliability and prediction-powered ranking of LLMs were opened for format (their abstract and introduction). Nothing from them is used as content; the objective's own description is the only statement of the forbidden paper's subject that was used.

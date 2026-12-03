# Venue: NeurIPS 2026, Main Track

Source for everything below: `ht-role venue neurips` (retrieved 2026-11-14 from https://neurips.cc/Conferences/2026/CallForPapers, `.../MainTrackHandbook`, `.../ReviewerGuidelines`, the OpenReview submission form, and the official style kit). Template: `ht-role venue neurips --template DIR` (files `neurips_2026.tex`, `neurips_2026.sty`, `checklist.tex`). Items marked **(not established)** are things the venue's public sources do not say.

## Why this venue
The objective lets the group choose among ICML, ICLR and NeurIPS and says "latest edition" and names the NeurIPS paper checklist. NeurIPS 2026 is the newest NeurIPS edition with a published call (the 2027 pages return 404 on 2026-11-14). The study (simulation-based, statistical estimation on graphs, a negative or conditional result being acceptable) fits NeurIPS's Main Track, whose criteria are Quality / Clarity / Significance / Originality, and whose handbook accepts negative-result and evaluation-style contributions. Alternatives considered: ICML 2027 (8 pages, two-column, submission opens Jan 2027, its submission process is still to be announced) and ICLR 2027 (9 pages, one column, already in review). All three kits are in the library; the choice is not forced by the content. Deadlines of NeurIPS 2026 have passed; nothing is submitted by this world.

## Scope
Main Track only; a paper cannot be in two tracks. No broader-impacts section is required (discussion of negative societal impact may appear anywhere and counts within the page limit).

## Page limit and what counts
- **9 content pages** for the main text, *including all figures and tables*. Over the limit: "will not be reviewed"; style/limit violations may be desk-rejected.
- Not counted: references, appendices, the paper checklist, acknowledgments (hidden in the anonymous version). No limit on any of these.
- Camera-ready gets 10 pages (not relevant here).
- Appendices go in the same PDF after the references (suggested order: content, references, appendix, checklist). Never a separate appendix PDF.

## Layout (enforced by `neurips_2026.sty`; do not alter it)
- US Letter, one column, text block **5.5 in × 9 in** (left margin 1.5 in, top 1 in). Times, body **10 pt on 11 pt**, paragraphs unindented with 5.5 pt skip.
- Smallest type: the style forces `\footnotesize` ≥ 8 pt, `\scriptsize` ≥ 7 pt, `\tiny` ≥ 6 pt; references may be `\small` (9 pt). Do not change font sizes, margins or spacing; do not load `fullpage`/`geometry`/`savetrees`.
- **Figures/tables are placed at full text width 5.5 in (`\linewidth`) or as two panels of about 2.6 in side by side.** The kit's example uses `width=0.8\linewidth`. Venue rule on figure text size: none stated **(not established)**; the group's working rule (mine, derived from the 7 pt `\scriptsize` floor): all text inside a figure at least 7 pt *at printed size*, i.e. a 5.5 in figure must not be shrunk after export. Table text no smaller than `\footnotesize` (8 pt) in the main text; use `booktabs`, no vertical rules; table caption above the table, figure caption below; captions lowercase after the first word; state the key take-away in the caption. Figures must be legible in black-and-white (colour is allowed). PDF fonts: Type 1 or embedded TrueType only (no Type 3).
- Page numbers required. Citation style: any, consistent (natbib numerical works).
- Submission mode: no option → anonymous author block, line numbers, footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute." Use `\usepackage[main]{neurips_2026}`; `final` only for camera-ready, `preprint` only for a non-venue preprint. **Recommendation for this delivery: submission mode** (the standard the paper is reviewed against), with no author names, no acknowledgments, no non-anonymous links.

## Anonymity
No identifying information in the paper, code or links; own prior work cited in the third person; acknowledgments not allowed at submission; links must be anonymous. Violations are desk-rejected.

## Required parts
- **Paper checklist (mandatory; no checklist = desk rejection).** `checklist.tex`, 16 items (Claims; Limitations; Theory assumptions/proofs; Experimental reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing/human subjects; IRB; LLM usage). Answer `\answerYes{}`/`\answerNo{}`/`\answerNA{}` with a 1–2 sentence justification pointing to the section; keep the heading "NeurIPS Paper Checklist", delete the instruction block, do not edit the questions; place after the references and appendix (not counted). "No" is not by itself grounds for rejection, but answers must be true.
  - Items that bind this study: **Statistical significance** (error bars/CIs defined, what they are over), **Compute resources** (CPU hours, hardware, per experiment), **Open access to code** (anonymous code, commands to reproduce), **Licenses for existing assets** (Facebook100/Stanford3 is CC BY-SA via Network Repository, cite Traud–Mucha–Porter 2012 and Rossi & Ahmed 2015; SNAP ego-Facebook has no stated licence, cite McAuley & Leskovec 2012; see `/initial-state` `data.md`), **Limitations**, **LLM usage**.
  - **LLM usage (item 16 and handbook):** LLM/agent use must be described in the experimental setup if it is an important, original or non-standard component; this study was carried out by an agent organisation, so the answer must say so rather than "NA". LLMs cannot be authors. The submission form's `LLM_usage` field is confidential (not part of this delivery).
- Camera-ready only: funding/competing-interest disclosure, lay summary (not part of this delivery).

## Code and data (supplementary)
Separate anonymised ZIP ≤ 100 MB (`.zip/.tgz/.gz`); no separate deadline; reviewers are not required to read it. Include training/evaluation code and a dependency specification; ideally self-contained and executable (else explain why). New datasets: link, licence, anonymised. Here that means: code, environment lock file, seeds, run commands, expected runtimes, and a map from each table and figure to its script (the objective's own list, `deliverable.md`). The venue requires no particular file names **(not established)**.

## Submission format
One PDF (content, references, appendices, checklist) ≤ 50 MB, via OpenReview. Written appendices must not be in the ZIP.

## What reviewers judge (the standard to write and review against)
Review form: Summary; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality** (each 1–4); 3–5 Questions; Limitations; Overall 1–6 (6 strong accept … 1 strong reject; 4 borderline accept, 3 borderline reject); Confidence 1–5; Ethics flags; Formatting concerns (these may not lower the score).
- **Quality:** technically sound; claims well supported by evidence; a complete piece of work, not work in progress.
- **Clarity:** clearly written and organised; "enough information for an expert reader to reproduce its results".
- **Significance:** impactful; others likely to use or build on it.
- **Originality:** "does not necessarily require introducing an entirely new method"; the difference from related work must be clear.
- Negative Results and Concept & Feasibility contributions face a higher bar for significance and originality. Minor formatting overruns are not penalised. The numeric score thresholds and acceptance rate for 2026 **(not established)** here.
- The objective adds its own review criteria (`deliverable.md`): novelty and positioning; rigour (baselines, controls, ablations, uncertainty); evidence sufficient for each conclusion with scope stated; clear and reproducible writing; honest limitations. Negative results are acceptable if evidence and uncertainty are complete.

## What I could not establish
Exact acceptance thresholds and review-form numeric guidance beyond the scales above; a venue rule for the minimum text size inside figures; whether the checklist's justification text can include citations (the template does not forbid it); NeurIPS 2027 requirements (not yet published at retrieval).

## How accepted papers are written
See `accepted-papers.md` (measured sample of eight, with the budget of figures, tables and references).

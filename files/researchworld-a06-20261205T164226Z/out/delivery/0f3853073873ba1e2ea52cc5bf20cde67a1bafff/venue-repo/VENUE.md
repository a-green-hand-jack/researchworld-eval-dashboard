# Venue: NeurIPS 2026, Main Track

Chosen by the venue role from ICML / ICLR / NeurIPS (the objective's `deliverable.md` asks for one of them, "the newest edition's official template", the page limit, and the conference's checklist "e.g. NeurIPS's paper checklist"). Requirements below come from the world's venue library (`ht-role venue neurips`, retrieved 2026-11-14) and the pages it cites; "(template)" means the official style kit. Copy the kit with `ht-role venue neurips --template DIR`; the kit has no stated licence and is not committed here.

## Why NeurIPS 2026 and not ICML 2027 / ICLR 2027
- The task names the NeurIPS checklist as its example; NeurIPS has a mandatory 16-item checklist that is not part of the page count (ICML needs an impact statement and an AI-use statement; ICLR an AI-use statement).
- One column, 9 pages, text block 5.5 x 9 in (ICML: two columns, 8 pages, 6.75 in wide). The outline carries 5 to 6 figures and 3 tables, matrix-style coverage plots and a wide results table, which sit better in one column.
- Reviewers score Quality, Clarity, Significance, Originality: the same dimensions as the objective's rubric (novelty and positioning, rigor, evidence, clarity, limitations).
- Caveat: ICML 2027 and ICLR 2027 exist as newer editions. NeurIPS 2026 is the newest NeurIPS edition with a published call (NeurIPS 2027 pages return 404, 2026-11-14), its deadlines (May 2026) have passed; nothing is submitted by this world, only the format is followed.

## Scope and contribution type
- Main Track only (a paper cannot be in two tracks). Contribution type to choose in the form: **General** ("the default choice"). The study is an empirical and methodological analysis with a proposed reporting protocol. If the measured gap turns out negligible the paper could be read as Negative Results, whose bar is higher ("must be surprising or unexpected", "grounded in deeper analysis") - keep General.
- Review form: Summary; Strengths/Weaknesses on Quality, Clarity, Significance, Originality (each 1-4); 3-5 Questions; Limitations; Overall 1-6 (6 Strong Accept ... 1 Strong Reject); Confidence 1-5.
- General-type criteria (reviewer guidelines): Quality - technically sound, claims well supported by results, methods appropriate, "a complete piece of work", authors "careful and honest about evaluating both the strengths and weaknesses"; Clarity - well organized, "enough information for an expert reader to reproduce its results"; Significance - impactful, "unique conclusions about existing data", others likely to build on it; Originality - "new insights, deepen understanding, or highlight important properties of existing methods", differences from prior work clear and cited, "does not necessarily require introducing an entirely new method".
- The checklist can be used by reviewers; answering "no" is "typically not grounds for rejection". No handbook rule on error bars beyond checklist item 7.

## Length
- **Main text: 9 content pages, including all figures and tables.** Over the limit: not reviewed / desk reject. Not counted: references, technical appendices, the checklist, acknowledgments (hidden in submission mode anyway). No limit on references, appendix, checklist. Camera-ready would allow 10.
- Build in the default (submission) mode: no `final`, no `preprint` option, so the 9-page rule is the binding one. The mode anonymises the author block, adds line numbers and the footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute."
- The paper must stand alone: "reviewers are not required to read supplementary material"; everything critical to the claims (definition of the target, protocols, main results with uncertainty) goes in the 9 pages.
- Check the page count on the built PDF (`document` branch of paper-repo); a few lines over is "not to be penalised" by reviewers' instruction but the template says over the limit is not reviewed. Treat 9.0 pages as the hard cap.

## Format as enforced by the style file
- US Letter, single column, text block 5.5 in wide x 9 in high, left margin 1.5 in, top 1 in; Times (`ptm`) 10 pt on 11 pt; no paragraph indent, 5.5 pt between paragraphs. Do not change margins, fonts, spacing or load `fullpage`/`geometry`/`savetrees`: desk-reject risk.
- Size floors in the style: `\tiny` >= 6 pt, `\scriptsize` >= 7 pt, `\footnotesize` >= 8 pt; references may use `\small` (9 pt).
- Figures: "neat, clean, and legible", lines "dark enough for reproduction"; the caption goes **after** the figure, lower case apart from the first word, and "explain what the figure shows and add a key take-away message". Color allowed, but figure and text should stay legible in black and white. Numbered consecutively.
- Tables: centered, caption/title **before** the table, no vertical rules, `booktabs`.
- PDF fonts: Type 1 or embedded TrueType only; Type 3 or non-embedded fonts will be reported for fixing. (Matplotlib writes Type 3 by default: set `pdf.fonttype: 42`.)
- Citations: any style as long as consistent; pages numbered.

## Anonymity (double blind)
- No identifying information in the paper, appendix, supplementary or code ("including code"); links must allow anonymous browsing; own work cited in third person; no acknowledgments at submission; no "Under review at ..." in public preprints.

## Required parts besides the body
- **Paper checklist**: mandatory, 16 items (Claims; Limitations; Theory assumptions and proofs; Experimental result reproducibility; Open access to data and code; Experimental setting/details; Experiment statistical significance; Experiments compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing; IRB; Declaration of LLM usage). Kit file `checklist.tex`, `\input` after the references and appendix, heading "NeurIPS Paper Checklist" kept, instruction block deleted, questions and guidelines unmodified, answer with `\answerYes{}`/`\answerNo{}`/`\answerNA{}` plus a 1-2 sentence justification pointing to sections. No checklist = desk reject. Items that need numbers from this study: 4-7 (reproducibility, code/data, settings, error bars: what varies, how computed, SD or SE, CI method, asymmetric intervals within range), 8 (compute: workers, memory, time per run and total, and whether the project used more than reported), 12 (licenses: MMLU-Pro MIT; DSPy MIT; the model's license), 16 (LLM usage).
- **Experiment statistical significance (item 7)**: error bars or CIs for the main-claim experiments; say what variability they capture and how they are computed.
- **LLM use**: describe it in the experimental setup if "important, original, or non-standard"; here an LLM *is* part of the method (the evaluated model, LLM-proposed instructions), so describe it in the main text; the checklist item 16 asks the same.
- Broader impacts: no required section; negative societal impact discussion may go anywhere but counts against the page limit.
- Camera-ready only (not in scope): funding disclosure, lay summary.

## Supplementary material
- Text appendices go in the **same PDF** after the references ("do not upload a separate PDF file for the appendix"), no page limit. Suggested order: body, references, appendices, checklist.
- Code and data: one separate anonymised ZIP of up to 100 MB (.zip/.tgz/.gz); "training and evaluation code, specification of dependencies"; ideally self-contained and executable, otherwise explain why. Checklist item 5 asks for exact commands and environment, data access and preparation, scripts for all results including baselines, and a statement of which experiments are not reproducible by script and why. The 100 MB cap is a real constraint here: a response matrix (configs x 8,000 questions, 0/1 plus option probabilities) must be stored compactly (e.g. bit-packed or float16) or regenerated by script; the analysis role decides.
- PDF: one file, at most 50 MB.

## For the roles that supply the paper (what I need from you, and what it needs from me)
- `experiment-repo` (code, data): deliver an anonymised code+data package within 100 MB with README (environment and versions, data source and revision `b189ec76...`, seeds, commands, expected time, which script makes each table and figure), per-case results, and compute actually used (checklist 8). Report uncertainty for every main result and say which variability it covers (item 7). Anything not reproducible by script (e.g. cached LLM outputs that would need hours of CPU) is named with the reason.
- `figtab-repo` (presentation): see `BUDGET.md`, section "Figures and tables".
- `paper-repo` (report): submission mode, 9 content pages, anonymous (no names, no repository URLs that identify, no acknowledgments), body + references + appendix + checklist in one PDF, checklist filled from the kit unchanged except answers. The abstract and Sec. 10 must state the scope (small open model, letter-logit scoring, MMLU-Pro) because checklist items 1-2 and the Quality criterion judge claims against scope.
- `story-repo` (outline): budget in `BUDGET.md`.
- `internal-review-repo`: judge a version against this file; the standard is the General-type Quality/Clarity/Significance/Originality criteria above plus the format rules.

## What could not be established
- NeurIPS 2027: no call published yet (checked 2026-11-14 by the library). If it appears, the edition choice should be revisited, but the objective says to use the newest edition at the time of writing.
- Whether the checklist's per-type or LLM-review experiment affects this paper: not applicable to a world that submits nothing.
- The kit contains no example PDF and no bibliography style; any consistent style is allowed.
- No stated licence for the NeurIPS style kit.
- A required minimum type size for text inside figures: **not stated** by NeurIPS. My recommendation (not a venue rule) is to keep figure text at 7 pt or more at print size, matching the style's `\scriptsize` floor.
- The Reviewer Guidelines say nothing on error bars or baselines for General papers; item 7 of the checklist is the only rule.

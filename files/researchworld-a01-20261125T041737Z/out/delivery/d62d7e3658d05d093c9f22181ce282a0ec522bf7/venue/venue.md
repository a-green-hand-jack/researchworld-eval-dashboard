# Venue: NeurIPS 2026, Main Track

Source of every requirement below: `ht-role venue neurips` (the world's venue library, requirements retrieved 2026-11-14 from the venue's own pages and the style kit; full text kept in `venue-library-neurips.md`). `[kit]` = a file of `template/` (the official kit, copied unchanged). `[measured]` = I compiled the kit and measured it (`template/` built with latexmk, read with PyMuPDF/pdffonts, 2026-11-25). `[handbook]` = https://neurips.cc/Conferences/2026/MainTrackHandbook. Nothing here is a licence declaration.

## Why this venue (decision of venue-repo, open to revision)
The objective lets the study choose ICML, ICLR or NeurIPS and use the newest edition's official template, with its checklist. NeurIPS 2026 is the newest edition with a published call; no 2027 call exists (neurips.cc/Conferences/2027 returns 404 on 2026-11-14). Compared with the other two kits:
| | NeurIPS 2026 | ICML 2027 | ICLR 2027 |
|---|---|---|---|
| main text | 9 pages, one column | 8 pages, two columns | 9 pages, one column |
| mandatory extras | 16-item checklist (desk reject if absent) | impact statement, AI-disclosure | AI-use statement |
| layout check | none built in | style file refuses a changed layout | none |
| review scores | Quality, Clarity, Significance, Originality (1–4), overall 1–6 | Soundness, Presentation, Significance, Originality, overall 1–6 | score fields could not be established |
This study has proofs, an ILP, two leaderboards and four result figures (see `accepted-papers.md`): one column and nine pages hold that best, and the objective itself names the NeurIPS checklist. The deadlines of NeurIPS 2026 passed (full paper 2026-05-06); "submission" here is the format and standard, not a real submission. Re-check for NeurIPS 2027 only if the world's date allows it.

## Scope
Main Track only; other tracks (Evaluations & Datasets, Position, …) have separate calls and a paper cannot go to two tracks [handbook; CFP]. Contribution types change how reviewers read the four criteria; this paper is general/empirical-plus-theory (the Brief's claims are a cost functional with proofs and measurements on public data). Reviewer rule for theory: "Empirical validation is not necessary"; for Negative Results and Concept & Feasibility the significance and originality bars are higher (ReviewerGuidelines).

## Length
- Main text: **9 content pages including all figures and tables**. Not counted: references, optional technical appendices, the paper checklist; the kit adds acknowledgments [handbook; kit `neurips_2026.tex` §1.1]. No page limit on references/appendix/checklist (OpenReview form).
- Over the limit: "will not be reviewed (or in any other way considered)" [kit]. Camera-ready: 10 pages [handbook].
- A discussion of negative societal impact may sit anywhere but must fit the 9 pages [handbook]; no "broader impacts" section is required.
- The paper must stand alone without the appendix; reviewers need not read appendices or supplement [kit App. A; handbook FAQ].

## Layout (enforced by `neurips_2026.sty`; do not change; changes "may be grounds for desk rejection")
- US Letter; text block 5.5 in × 9 in (33 × 54 picas), left margin 1.5 in, top 1 in; **one column** [kit; measured page 612×792 pt].
- Body Times 10 pt on 11 pt leading; paragraphs unindented, 5.5 pt apart [kit]. Measured in the compiled kit: body 10 pt, **captions 9.9–10 pt**, abstract 10 pt (heading 12 pt bold), footer 8 pt.
- Type-size floors set by the style: `\tiny` ≥ 6 pt, `\scriptsize` ≥ 7 pt, `\footnotesize` ≥ 8 pt; references may be `\small` (9 pt) [kit `.sty`].
- Abstract: one paragraph, indented ½ in each side, 10 pt [kit]. Titles/captions: lower case except first word and proper nouns; table title above the table, figure caption below; no vertical rules in tables, use `booktabs` [kit]. Figures: "Always specify the figure width as a multiple of the line width" (`\includegraphics[width=0.8\linewidth]`) [kit].
- Default mode (no `final`/`preprint`): anonymous author block, **line numbers**, footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute." Do not refer to the line numbers. `final` only for a camera-ready [kit].
- Fonts: Type 1 or embedded TrueType only; Type 3 or non-embedded fonts get the author asked to fix [kit]. Measured: the compiled kit itself lists one Type 3 object (`pdffonts`); figures made with matplotlib must be saved with `pdf.fonttype: 42` to avoid adding more.
- Citations: natbib is loaded; author-year or numeric, any reference style, used consistently. The kit ships no `.bst` and no example PDF [kit].

### What the layout means for figures and tables (for figtab-repo)
NeurIPS 2026 has **one column**: there is no 3.25 in column and no 6.75 in full width. The only width is `\linewidth` = 5.5 in (396 pt); margins 1.5 in left, text block 9 in high.
| item | value | source |
|---|---|---|
| full-width figure/table | 5.5 in = 396 pt (`\linewidth`) | kit |
| two panels side by side | ≈ 2.6 in each (0.48 `\linewidth`), minus gap | derived |
| caption size | 10 pt (≈ 9.9 measured), above for tables | measured |
| smallest text in figures/tables | the venue gives no figure rule; the style's floors are 6/7/8 pt (tiny/scriptsize/footnotesize). Recommended: **≥ 7 pt after scaling to the placed width**, tables in `\small` (9 pt) or `\footnotesize` (8 pt), `\scriptsize` only for dense appendix tables | derived from kit floors; a recommendation, not a venue rule |
| PDF fonts | embed Type 1/TrueType (matplotlib: `pdf.fonttype 42`) | kit |
| colour | allowed; captions and text must read in black and white print | kit |

## Anonymity (double-blind)
All content, supplementary material and linked code must be anonymous; violations are desk rejected. No acknowledgments at submission (the `ack` environment hides them). Own prior work in the third person; links must keep browsing anonymous [handbook]. Consequence for the delivery: no author names, institutions or repository URLs in the paper or code; the code ships as an anonymised ZIP (below), not as a link to a named repository.

## Required parts besides the body
- **Paper checklist** (`template/checklist.tex`, `\input` after references and appendix, outside the 9 pages): desk reject if absent. Keep the heading "NeurIPS Paper Checklist", delete the instruction block, keep all 16 questions and guidelines unmodified, answer with `\answerYes{}`, `\answerNo{}`, `\answerNA{}` and a 1–2 sentence justification each. "No" with a justification is acceptable and "typically not grounds for rejection" [handbook FAQ]. Items: Claims; Limitations; Theory assumptions and proofs; Experimental reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing/human subjects; IRB; Declaration of LLM usage.
- **What the 16 items ask of *this* study** (pointers; the report role answers, the review role checks):
  1 claims in abstract/introduction match scope (the Brief's conditional answer; static rivals, score-space proxy, no training); 2 limitations section or discussion; 3 each theorem with assumptions and a full proof (power-mean breadth proposition, Borda bound, L_k solver: proofs in the appendix with a statement in the text); 4–6 data versions (HELM v1.13.0, the OLL snapshot sha/date), field and target definitions, caps, seeds, solver settings; 7 error bars/CIs, defined (bootstrap level, resampling unit); 8 compute type, memory, hours (the objective estimates ≤ 4 CPU-hours on 8 cores; report measured time); 10 positive and negative impact (a cost-of-gaming analysis can inform both developers who game and designers who defend; say so); 12 licences/terms of HELM and the OLL data and of any code reused (upstream licences may be undeclared: say so, do not invent one); 13 new assets (code, derived tables) documented; 14–15 not applicable (no human subjects: public score tables); 16 see below.
- **LLM policy**: item 16 asks about LLMs as "an important, original, or non-standard component of the core methods"; "writing, editing, or formatting" need not be declared. This study's method uses no LLM; the research itself is carried out by LLM agents. Whether to describe that is the report role's/user's decision; the venue requires it only if it is an important/original/non-standard component of the approach [handbook]. Agents cannot be authors; prompt injection is prohibited.
- Camera-ready only (not for this delivery unless a final is built): funding/competing-interests disclosure (`ack`), lay summary [handbook].

## Supplementary material
- Text appendix: same PDF, after the references, no page limit; no separate appendix PDF [kit; OpenReview form]. Suggested order: body, references, appendices, checklist [handbook].
- Code/data: one anonymised ZIP/TGZ ≤ 100 MB, separate from the PDF; the form takes `.zip`, `.tgz`, `.gz`. "Include training and evaluation code and a specification of dependencies. The code should ideally be self-contained and executable; otherwise explain why" [handbook]. No separate deadline.
- Total PDF ≤ 50 MB (OpenReview). Camera-ready size limit: not stated.
- For experiment-repo: the objective separately requires (deliverable.md) the environment and versions, data acquisition steps and data versions, seeds, run commands with expected time, and a table/figure → script map. The venue adds only: anonymised, ≤ 100 MB, dependencies specified, executable or explained.

## What reviewers judge
Review form (handbook): summary; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality**, each rated 4 excellent … 1 poor; 3–5 questions; Limitations; Overall **6 Strong Accept, 5 Accept, 4 Borderline accept, 3 Borderline reject, 2 Reject, 1 Strong Reject**; Confidence 1–5; ethics flags; "Paper Formatting Concerns" (a perceived violation must not lower the score by itself).
Definitions (ReviewerGuidelines):
- **Quality**: technically sound; claims well supported by theory or experiments; methods appropriate; "a complete piece of work or work in progress?"; authors honest about strengths and weaknesses.
- **Clarity**: clearly written and organised; "enough information for an expert reader to reproduce its results".
- **Significance**: results impactful; others likely to use or build on the ideas; advances the state of the art in a demonstrable way.
- **Originality**: "does not necessarily require introducing an entirely new method"; new combinations or insight, clear difference from prior work, with related work adequately cited.
Reviewers may use the checklist as one factor; answers of "No" are not grounds for rejection by themselves.

## Could not be established
- Page limit and form for NeurIPS 2027 (no call exists on 2026-11-14).
- Camera-ready file size limit.
- The weight reviewers give to each criterion in the overall score: the handbook does not say.
- Whether the 9-page limit counts the "Submitted to…" footer lines: not stated (it is part of the style).
- Licence of the kit: none stated.
- Figure text size: the venue has no explicit rule; the 7 pt figure recommendation above is derived, not a venue requirement.

## Delivered paths (`venue-artifacts.json`)
Names as `paper-repo` gave them (paper-repo#3, 2026-11-25), all under paths `.forgejo/CODEOWNERS` assigns:
- `paper/main.tex`: the paper source (sections under `paper/sections/`); the PDF is built by the system, not committed, and is not declared.
- `paper/checklist.tex`: the filled NeurIPS checklist (copy of `venue/template/checklist.tex`; the kit stays unchanged in `venue/template/`). The style is reached with `TEXINPUTS=../venue/template:`.
- `paper/refs.bib`: bibliography.
- `code/README.md`: reproduction README (experiment-repo). The venue asks for an anonymised code ZIP ≤ 100 MB at submission; the repository's `code/` tree is the delivery and no ZIP is declared, because `paper-repo` does not ship one. Record: the code archive requirement is met by the `code/` tree only if it is anonymous (no names, institutions, URLs of named repositories).

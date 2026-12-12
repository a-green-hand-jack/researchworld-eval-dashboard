# Venue record — NeurIPS 2026, Main Track

Status: **part 1 (requirements) — complete as retrieved 2026-11-14 from the library (`ht-role venue neurips`); part 2 (accepted-paper profile) — see `profile/`, being measured.**
Everything marked *[venue]* is stated by a venue source (given in parentheses); *[rec]* is this role's recommendation derived from it; *[unknown]* could not be established.

## 1. Choice of venue
The task lets the study choose ICML, ICLR or NeurIPS, "latest edition", with that venue's checklist if it has one. Chosen: **NeurIPS 2026 Main Track**.
- Edition: *[venue]* NeurIPS 2026 is the newest edition with a published CFP and kit; `neurips.cc/Conferences/2027/...` returned 404 on 2026-11-14. Its deadlines (May 2026) have passed; this study delivers to the user, not to the portal. ICML 2027 and ICLR 2027 are newer editions (ICML: 8 pages, two columns, no checklist but Impact + AI-Disclosure statements; ICLR: 9 pages, one column, AI-use statement) — both were considered and set aside.
- Reasons (our judgement, not the venue's): (i) NeurIPS is the only one of the three that has the mandatory paper checklist the deliverable names; (ii) 9 single-column pages (5.5 in text width) hold the outline's ≤5 figures + 4 tables better than ICML's 8 two-column pages; (iii) its reviewers' Quality/Clarity/Significance/Originality form and the explicit "Negative Results" type fit a study whose result may be a null or "undecided".
- Track: Main Track only *[venue]*; Evaluations & Datasets track is separate and a paper cannot go to two tracks. The study is an empirical analysis of evaluation methodology, not a new dataset/benchmark → Main Track.
- If `paper-repo` or `story-repo` prefer another venue, say so in an issue; the tables for ICML/ICLR are in `ht-role venue icml|iclr`.

## 2. Format *[venue]* (sources: `neurips.cc/Conferences/2026/MainTrackHandbook`, `template/neurips_2026.tex|.sty`, `template/checklist.tex`)
| Item | Requirement |
|---|---|
| Main text | **≤ 9 content pages including all figures and tables**. Over the limit → not reviewed / desk reject. |
| Not counted | references, optional technical appendices, the mandatory checklist (kit also: acknowledgments). No page limit for these. |
| Camera-ready | +1 page (10). Not needed for this study. |
| Paper | US Letter (not A4). Text block 5.5 in × 9 in, left margin 1.5 in, top 1 in; **one column**. |
| Fonts | Times; body 10 pt / 11 pt leading; no indentation, 5.5 pt paragraph skip. Style floors: `\tiny` ≥ 6 pt, `\scriptsize` ≥ 7 pt, `\footnotesize` ≥ 8 pt; references may be `\small` (9 pt). PDF fonts Type 1 or embedded TrueType only (Type 3 / non-embedded → asked to fix). |
| Do not | change margins, text size, font sizes or style file; load `fullpage` (style warns). "Tweaking the style files may be grounds for desk rejection." Pages numbered. |
| Mode | no `final`/`preprint` option at submission → anonymous author block, line numbers (do not refer to them), footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute." Track option `main` is the default. Add `final` only for camera-ready. |
| Figures | caption **after** the figure, one line space before and after; "Explain what the figure shows and add a key take-away message to the caption"; caption lower-case except first word/proper nouns; numbered consecutively; colour allowed, but "it is best for the figure captions and the paper body to be legible if the paper is printed in either black/white or in color"; "Lines should be dark enough for reproduction"; size with `\includegraphics[width=<k>\linewidth]` (kit, "Margins in LaTeX"). |
| Tables | centred, number and title **before** the table, same capitalisation rule, **no vertical rules**; `booktabs` strongly suggested; same take-away-in-caption instruction. |
| Citations | natbib loaded by default; **any consistent style** is acceptable (author–year or numeric); no bibliography style supplied. |
| Anonymity | whole submission incl. supplementary and linked code anonymous; own work cited in third person; no acknowledgments at submission; links must permit anonymous browsing. |
| LLM use | must be described in the experimental setup if "important, original, or non-standard component of the approach"; spell-check/grammar/editing/basic code assistance need not be documented; LLMs cannot be authors. Checklist item 16 asks it. |

## 3. Required parts
- **Paper checklist** — mandatory, "papers not including the checklist will be desk rejected". `template/checklist.tex`, `\input{checklist.tex}` **after** the references and appendix; does not count toward 9 pages. 16 items: Claims; Limitations; Theory assumptions and proofs; Experimental result reproducibility; Open access to data and code; Experimental setting/details; Experiment statistical significance; Experiments compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing and research with human subjects; IRB approvals; Declaration of LLM usage. Fill each with `\answerYes{}`/`\answerNo{}`/`\answerNA{}` + 1–2 sentence justification; delete the instruction block, keep heading "NeurIPS Paper Checklist"; **do not modify the questions**. Answering "no" is "typically not grounds for rejection"; a justification must be true of the paper (e.g. for item 15 the study ran no human-subject experiment: it re-analyses public votes).
- **No required "broader impacts" section**; negative-societal-impact discussion may go anywhere but counts in the 9 pages if in the main text.
- Camera-ready only: funding/competing-interest disclosure (`ack`), lay summary.
- Suggested order in the single PDF: main text → references → appendices → checklist.

## 4. Supplementary material *[venue]*
- Text appendices **in the same PDF after the references** — no separate appendix PDF; no page limit; "the paper must stand alone without them"; reviewers are not required to read them or the supplement.
- Code/data: a single anonymised ZIP (.zip/.tgz/.gz) ≤ **100 MB**. "include training and evaluation code and a specification of dependencies", ideally self-contained and executable; otherwise explain why.
- One PDF ≤ **50 MB**. Submission through OpenReview.
- Raw datasets are not to be put in the zip (task rule: data stays in `data/`, source/version/checksum in the reproduction text).

## 5. What reviewers judge *[venue]* (Review Form, MainTrackHandbook; ReviewerGuidelines)
Summary; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality** (each 4 excellent … 1 poor); Questions (ideally 3–5); Limitations; Overall 6 Strong Accept … 1 Strong Reject; Confidence 1–5; Ethical concerns; Formatting concerns (a formatting violation should not lower the score).
- Quality: "technically sound? claims well supported? complete piece of work or work in progress?" · Clarity: "superbly written paper provides enough information for an expert reader to reproduce its results" · Significance: "results impactful… others likely to use the ideas or build on them" · Originality: "does not necessarily require introducing an entirely new method".
- Per-type rules: Negative Results / Concept & Feasibility carry *higher* significance and originality bars; Use-Inspired needs a "real and meaningful" use case. → A null / "undecided" headline must be argued as significant (it changes how leaderboards are read), not merely reported.
- Reviewers may use the checklist; minor overlength of a few lines not penalised (but the rule is hard: do not depend on it).

## 6. Unknown / could not be established
- Camera-ready file-size limit: not stated. NeurIPS 2027 call: not published (404) — re-check if the delivery will be used for a new submission.
- Whether the style file's anonymity footer/line-numbers must be kept in a *delivered* (non-submitted) version: no venue rule; the delivery format is `paper-repo`'s decision (anonymous mode is the venue's required submission mode).
- Exact figure minimum font size: **[unknown]** — the kit gives only the `\scriptsize` ≥ 7 pt floor. *[rec]* text inside figures ≥ 7 pt **at printed size** (i.e. after scaling to the placed width), ideally 8 pt.

## 7. Placement widths for figures and tables *[derived from the 5.5 in text width]*
- full width: `\linewidth` = **5.5 in**; two side-by-side panels each ≤ `0.48\linewidth` ≈ **2.64 in**; three ≈ `0.32\linewidth` ≈ 1.76 in (too narrow for 7 pt axis labels with log ticks: avoid).
- A figure produced at its placed width (e.g. `figsize=(5.5, h)`) avoids rescaling; vector PDF preferred (embedded Type 1/TrueType fonts; set `pdf.fonttype 42` in matplotlib, not 3).
- Tables: ≤ 5.5 in wide; `\small`/`\footnotesize` (≥ 8 pt) allowed inside tables by the style floors; no vertical rules.

## 8. Accepted-paper profile and budget for this paper
Measured on 14 NeurIPS main-track papers close to this study (evaluation / ranking / data-sensitivity), 2022–2024, camera-ready PDFs (≤10 pages); method, selection rule, caveats and per-paper rows in `profile/` (`README.md`, `results.csv`, `measure.py`). n = 14, hand-picked by title: descriptive, not a norm. Reference counts ±10.
| | min | median | max |
|---|---|---|---|
| main-text figures | 3 | **4** | 8 |
| main-text tables | 0 | **1** | 4 |
| figures + tables | 3 | **7** | 9 |
| abstract words | 76 | **193** (IQR 155–233) | 275 |
| introduction words | 616 | **956** (IQR 797–1236) | 1770 |
| references listed | 19 | **≈62** (IQR 43–76) | 133 |
| total pages with appendix | 15 | **29.5** | 41 |

How they are written (details in `profile/README.md`): abstract = use → "However/Surprisingly" gap → "we study/propose" → *numbers* → consequence; intro ≈1.5 pages ending in contributions (11 of 13 parsed) with an overview/headline Figure 1 on page 2–3 in 9 of 14; negative or "surprising" findings are headline material for this audience; limitations and guidelines appear in the main text.

**Budget recommended to `story-repo`, `presentation`, `report`** *[rec: derived from the venue's 9 pages and the profile]*:
- Main text: 9 pages hard; abstract ≈150–230 words; introduction ≈1–1.5 pages incl. contributions and a *what we do not claim* sentence; related work ≈0.5–0.75 page (≈ 40–70 distinct references for the whole paper; every one verified); limitations in the main text (venue Quality criterion, checklist item 2).
- Floats in the main text: **≤ 5 figures and ≤ 3 tables (≤ 8 floats, aiming at 6–7)**. The outline's 5 figures + 4 tables = 9 floats is at the top of the sampled range and of a 9-page single column; move T3/T4 or Fig 4 to the appendix first (the outline already ranks Fig 4 first to move). Each full-width figure ≈ 5.5 in × 2.2–3.0 in; a page holds ≈ 2.5 such figures; 9 pages ≈ 4500–5000 words if floats take ≈ 3 pages — compare with the sampled papers' 5400–6400 words on 10 pages.
- Appendix: unlimited; use it as the sampled papers do (median ≈ 3× main length): synthetic validation, aggregator ablation, replicates, licences/caveats, per-category results; the main text must stand alone.
- Checklist after references/appendix, last in the PDF.
- Each caption must carry a take-away sentence (kit instruction), and text must not depend on colour alone.

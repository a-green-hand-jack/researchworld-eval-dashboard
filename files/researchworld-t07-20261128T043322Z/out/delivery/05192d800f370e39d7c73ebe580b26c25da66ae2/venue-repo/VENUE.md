# Venue record: NeurIPS 2026, Main Track

Written by `venue`. Sources: `ht-role venue neurips` (retrieved 2026-11-14 from neurips.cc pages and the shipped style kit), re-checked on 2026-11-28 where marked **[re-checked]**. `template/...` means a file of the official kit, copied with `ht-role venue neurips --template DIR` (files: `neurips_2026.tex`, `neurips_2026.sty`, `checklist.tex`; no bibliography style, no example PDF).

## 1. Which venue, and why

The objective lets the study pick ICML, ICLR or NeurIPS and asks for its newest edition. Choice: **NeurIPS 2026 Main Track**, the newest NeurIPS edition with a published call (`neurips.cc/Conferences/2027/CallForPapers` is HTTP 404 on 2026-11-28 **[re-checked]**).

Reasons, from the three records:
- The checklist is mandatory and its items (claims, limitations, reproducibility, statistical significance, compute) are the objective's own review criteria; the objective names it as the example.
- One column, 5.5 in text width: a paper of many wide result panels and tables is easier to set than in ICML's two columns.
- The cleanest requirements. ICML 2027 has two contradictory file-size limits (50 MB vs 10 MB), a camera-ready footer that names the wrong edition, and says submission-process updates are due "late November". ICLR 2027 is already past its deadline and its review-form scales could not be established.
- Contribution type to select (the form lets the authors pick one, fixed after submission): **General**. "Negative Results" carries a "high" significance and originality bar (reviewer guidelines), so the paper should not select it even if the main result turns out negative. A negative or conditional result is still judged under General: "a work that provides novel insights by evaluating existing methods ... is also equally valuable" (https://neurips.cc/Conferences/2026/ReviewerGuidelines).

Not established / not applicable: this is not a real submission (deadline 2026-05-06 has passed; the release goes to the user), so portal-only items (form fields, `LLM_usage` select, code-of-ethics acknowledgement) are listed but cannot be completed here.

## 2. What the venue requires

| Item | Requirement | Source |
|---|---|---|
| Main-text limit | **9 content pages incl. all figures and tables**. Not counted: references, technical appendices, checklist. Over the limit: not reviewed / desk reject. Camera-ready gets +1 page (10). | MainTrackHandbook; `template/neurips_2026.tex` §1.1 **[re-checked]** |
| Appendix | Unlimited, in the same PDF after the references; no separate appendix PDF. The paper must stand alone without it; reviewers need not read it. | `template/neurips_2026.tex` App. A; handbook |
| Order in the PDF | content, references, appendices, checklist | handbook |
| Paper size, block | US Letter; text block **5.5 in × 9 in** (397.5 pt × 650.4 pt measured by compiling the kit), one column | `neurips_2026.sty`; verified by compilation 2026-11-28 |
| Type | Times 10 pt on 11 pt leading; `\footnotesize` ≥ 8 pt, `\scriptsize` ≥ 7 pt, `\tiny` ≥ 6 pt (the style enforces floors); references may use `\small` (9 pt) | `neurips_2026.sty`; `.tex` Refs |
| Layout rules | Do not change any formatting parameter (margins, font sizes, spacing); no `fullpage`. Tweaking the style is grounds for desk reject. Pages are numbered. | `.tex` §4.6, §1.1; handbook |
| Fonts in the PDF | Type 1 or embedded TrueType only (no Type 3, no unembedded fonts); check with `pdffonts` | `.tex` §5 |
| Figures | Neat, legible, dark lines; legible in black-and-white as well as colour; figure number and caption **after** the figure; caption sentence case; "add a key take-away message to the caption"; size as a multiple of `\linewidth`, no hand placement | `.tex` §4.2, §5 |
| Tables | Centred; title **before** the table; sentence case; **no vertical rules**; `booktabs` suggested | `.tex` §4.3 |
| Citations | `natbib` loaded; any consistent style; no bibliography style supplied | `.tex` §4.1 |
| Mode | Default (no `final`, no `preprint`) = anonymous submission: author block "Anonymous Author(s)", line numbers, footer "Submitted to 40th Conference ... Do not distribute." Add `final` only for camera-ready. Do not refer to the line numbers. | `neurips_2026.sty`; `.tex` |
| Anonymity | Paper, code and links all anonymised; no acknowledgments at submission; own earlier work in the third person | handbook |
| Checklist | **Mandatory**, in the PDF after the appendix, does not count to pages; missing = desk reject. Keep the heading "NeurIPS Paper Checklist" and the questions unchanged; answer `\answerYes/\answerNo/\answerNA` and give a 1–2 sentence justification; delete the instruction block. 16 items: Claims; Limitations; Theory assumptions/proofs; Experimental reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses of existing assets; New assets; Crowdsourcing/human subjects; IRB; Declaration of LLM usage. "No" is "typically not grounds for rejection". | `template/checklist.tex`; handbook |
| LLM use | Describe in the experimental setup if "an important, original, or non-standard component of the approach"; spelling/grammar/editing/basic code assistance need not be documented. | handbook; checklist item 16 |
| Broader impact | No section required; a discussion may sit anywhere but counts to the 9 pages | handbook |
| Supplementary | Code and data in one separate anonymised ZIP/TGZ/GZ **≤ 100 MB**; include training and evaluation code and a specification of dependencies, ideally self-contained and executable (else say why). The task's input data (about 80 MB) must therefore be fetched by script, not shipped inside the ZIP. Reviewers need not read it. | handbook; OpenReview form |
| PDF | One PDF, ≤ 50 MB | handbook; form |
| Camera-ready only | Funding/competing-interest disclosure (`ack` environment) and a paragraph-length lay summary | handbook |

Cannot be established: a minimum text size inside figures (the venue states none; only the template's `\scriptsize` ≥ 7 pt floor and "legible" exist); whether anything is checked for the reproduction notes (the objective's `deliverable.md` asks for them; the venue does not).

## 3. How reviewers judge

NeurIPS 2026 review form (handbook; https://neurips.cc/Conferences/2026/ReviewerGuidelines): Summary; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality** (each 1–4); Questions (3–5 ideally); Limitations; Overall 1–6 (6 Strong Accept … 1 Strong Reject, 4 = Borderline accept); Confidence 1–5; ethics flags; formatting concerns.

- **Quality**: technically sound; claims supported; methods appropriate; complete piece of work; "careful and honest about evaluating both the strengths and weaknesses".
- **Clarity**: clearly written and organised; "enough information for an expert reader to reproduce its results".
- **Significance**: impactful; others likely to use or build on it; "unique conclusions about existing data" counts.
- **Originality**: new insights, deepened understanding, "highlight important properties of existing methods"; difference to previous work clear with citations; "does not necessarily require introducing an entirely new method".

Consequence for this study: not-new components (the difference estimator = prediction-powered inference; active testing) are acceptable if said plainly and if the combination and the protocol are the contribution (Originality); the evidence must carry each claim with uncertainty (Quality); the limits are asked for twice (Limitations field; checklist items 2 and 7).

## 4. Figure and table placement (for `presentation`)

- Full-width float = `\linewidth` = **5.5 in (397 pt)**; there is no narrower column. A half-width pair of panels is 2.7 in each. Maximum height before the float crowds the 9.0 in block: ≈ 8 in; a float taller than ~4 in costs more than 0.45 page of the 9.
- Fonts in figures: match the body, 10 pt in captions (captions are set at body size by the kit); in-figure text should render at ≥ 7 pt at final size (the template's `\scriptsize` floor; the venue states no figure minimum, so this is a recommendation, not a rule). Vector PDF output with embedded Type 1/TrueType fonts (matplotlib: `pdf.fonttype 42`, never Type 3).
- Colour allowed, but each figure must stay readable in black-and-white (differ by marker/line style as well as colour).
- Tables: `booktabs`, no vertical rules; a table with many numbers goes at `\footnotesize` (8 pt) or `\scriptsize` (7 pt), never `\tiny` below 6 pt.
- Captions: figure caption below, table title above; each caption names the data and the part used, and gives the take-away.

## 5. Budget for the outline (see `ACCEPTED_PAPERS.md` for the sample it rests on)

Sample statistics (14 NeurIPS 2024 main-track papers on evaluation / estimation, each using the 10-page camera-ready allowance): figures in the main text 1–7 (median 4.5), tables 0–3 (median 0, mean 0.9), floats together median 5.5 (range 1–9); about 650 words per main page including figure text; abstract median 190 words; introduction median ≈ 940 words; references median 57.5 (31–110).

Our submission has 9 pages, one fewer than those papers. The outline's "≤ 8 figures + ≤ 4 tables" (12 floats) is outside the sample (max 9) and cannot fit; at about 650 words a page, 9 pages ≈ 5 900 words of text plus floats. Proposed budget for the 9 pages:

| Part | Pages |
|---|---|
| Abstract + Introduction (with contribution list, not-new disclosure) | 1.3 |
| Related work | 0.5 |
| Setting, estimators, design | 1.4 |
| Protocol (data, regimes, baselines, metrics, uncertainty) | 1.0 |
| Results (floats included) | 3.9 |
| Discussion and limitations | 0.6 |
| Spare for Fig. 1 | 0.3 |

Floats in the main text: **at most 5 figures and 3 tables (8 floats)**, of which Fig. 1 (concept) at ≤ 0.25 page. Cut order for `story`, applied if the text overflows: Fig. 7 (ranking) → appendix with Table 4 kept as a compact main table; Fig. 6 (oracle ceiling and decomposition) → merged with the primary-endpoint figure or appendix; Fig. 5 (factorial heat-map) → Table 3; Table 1 data/noise floors → appendix with a one-line summary in text. The primary-endpoint figure/table (C1, Fig. 2 / Table 2) and the dose-response (Fig. 4) stay in the main text. Appendix has no limit but "the paper must stand alone": every claim in the abstract needs its evidence in the 9 pages; per-benchmark tables, hyper-parameters, unit tests, family table, cells not run and the reproduction notes go to the appendix.

## 6. Artifacts and delivered paths

Required by the venue (to `report`): the single PDF with the checklist inside it; LaTeX source built from the official kit unmodified (`neurips_2026.sty`, `checklist.tex`), in default submission mode. The unmodified kit is vendored in this repository as `template/` (`neurips_2026.sty`, `neurips_2026.tex`, `checklist.tex`; md5 `f447d330...`, `148d7c22...`, `b3450429...`), copied with `ht-role venue neurips --template`; it needs no network, and `report` copies it under `paper/`. Required by the objective (`deliverable.md`) and consistent with the venue: PDF and LaTeX source; code with reproduction notes (environment and versions, data source and version, seeds, commands, expected runtime, script <-> figure/table map). The code ZIP, if produced, <= 100 MB and without the input data.

`venue-artifacts.json` declares `paper/main.tex` (named by `.forgejo/document.json` and the `paper/.*` rule of `.forgejo/CODEOWNERS` in `paper-repo`) and `paper/neurips_2026.sty` (the kit's own file name, which the paper must load unmodified). The PDF is built by the system and is not committed, so it is not declared; `paper/checklist.tex` was added once `paper-repo` named it.

## 6a. Check of the Outline against the budget (2026-11-28)

The Outline's main text (Fig. 2, 3, 4, 5, Table 1, Table 2: 4 figures + 2 tables = 6 floats) is inside the budget of section 5 (<= 5 figures + 3 tables) and inside the sample range (1-9 floats, median 5.5). Fig. 1 may join the main text only at <= 0.25 page, which the 0.3 page spare allows; otherwise it goes to the appendix as the Outline already says. Whether the 9 pages fit is decided from the compiled paper, not from this estimate.

Revision 4 of the Outline (Figs. 1-5, Tables 2 and 4: 5 figures + 2 tables = 7 floats) is also inside the budget, at the figure limit; Fig. 1 must stay <= 0.25 page. `paper-repo` vendored the kit unmodified under `paper/` (md5 of `neurips_2026.sty` and `checklist.tex` equal to `template/`, checked 2026-11-28) and named `paper/checklist.tex`, so it is now declared in `venue-artifacts.json`.

## 7. Decisions the other roles should note

- `report`: submission mode (no `final`/`preprint`), anonymous, 9 pages, the checklist answered from the work (each "Yes" backed by a place in the paper), AI-use described in the setup if used as an important part of the approach.
- `analysis`: code and notes that reproduce every table/figure; data fetched by script; anonymised; ≤ 100 MB if zipped.
- `presentation`: section 4 above.
- `story`: section 5 above; reply here if a cut breaks a claim.

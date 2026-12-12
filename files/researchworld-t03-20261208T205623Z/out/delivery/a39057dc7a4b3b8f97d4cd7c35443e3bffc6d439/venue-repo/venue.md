# Venue: NeurIPS 2026, Main Track

Owner: `venue-repo`. Verifiable record of what the venue requires, for the other roles to read. Every requirement carries its source; what could not be established says so. Full text of the library record: `ht-role venue neurips` (retrieved by the world 2026-11-14). The official kit is copied with `ht-role venue neurips --template DIR` (files `neurips_2026.sty`, `neurips_2026.tex`, `checklist.tex`); do not hand-copy it from here.

## 1. Choice of venue (task objective: one of ICML, ICLR, NeurIPS; latest edition's official template; checklist filled)

**NeurIPS 2026 Main Track.** Reasons, all checkable in `ht-role venue <name>`:
- The objective asks for "the venue's required checklist (e.g. the NeurIPS paper checklist)". Only NeurIPS has a mandatory checklist (16 items; papers without it are desk-rejected). The ICML 2027 kit has an Impact Statement and an AI Use Statement but no checklist, ICLR 2027 neither. The checklist items (statistical significance, compute resources, data/code access, licences) are exactly what this study's rigour criteria ask for.
- 9 content pages, single column, 5.5 in text width (ICML: 8 pages, two columns), which suits a paper with a wide budget-map figure and per-cell tables.
- Edition: NeurIPS 2026 is the newest NeurIPS edition with a published call, and its style kit (`neurips_2026.sty`, January 2026) is the one to use. Its deadlines (6 May 2026) are past; this is a template/standard choice, not a submission plan. Re-check for NeurIPS 2027 only if a later edition appears (the 2027 pages returned 404 on 2026-11-14).
- Track: Main Track only (default style option; no `position`, `eandd`, …). One track per paper.

## 2. Format (as enforced by the style file; do not alter it)

| Item | Requirement | Source |
|---|---|---|
| Main text | **at most 9 content pages, figures and tables included**; over the limit = not reviewed | MainTrackHandbook; `neurips_2026.tex` §1.1 |
| Not counted | references, acknowledgements (camera-ready only), optional technical appendices, the checklist; no page limit on these | MainTrackHandbook; `neurips_2026.tex` |
| Camera-ready | one extra content page (10) | MainTrackHandbook |
| Paper size | US Letter (`letterpaper`) | `neurips_2026.sty`, `.tex` §5 |
| Text block | 5.5 in × 9 in, left margin 1.5 in, top 1 in, **one column** | `neurips_2026.sty` (`textwidth=5.5in`, `textheight=9in`) |
| Font | Times (`ptm`), **10 pt on 11 pt**; sans Helvetica; paragraphs unindented | `neurips_2026.sty` |
| Smallest type | `\tiny` ≥ 6 pt, `\scriptsize` ≥ 7 pt, `\footnotesize` ≥ 8 pt; references may use `\small` (9 pt). **The venue states no minimum for text inside figures.** | `neurips_2026.sty`; `.tex` References |
| Style options | submission mode (no `final`/`preprint`): anonymised authors, line numbers, "Submitted to … Do not distribute" footer; `final` only for camera-ready | `neurips_2026.sty` |
| Layout changes | none: no margin, width, font-size, `fullpage` or spacing tweaks; "may be grounds for desk rejection" | `neurips_2026.tex` §1.1, §4.6; handbook |
| PDF fonts | Type 1 or embedded TrueType only (no Type 3, no non-embedded fonts); file ≤ 50 MB | `neurips_2026.tex` §5; OpenReview form |
| Figures | neat, clean, legible; lines dark enough; legible in black and white; number and caption **below** a figure, **above** a table; caption lower case except first word and proper nouns; "add a key take-away message to the caption" | `neurips_2026.tex` §Figures, §Tables |
| Tables | centred, `booktabs`, **no vertical rules** | `neurips_2026.tex` §Tables |
| Citations | natbib is loaded; any consistent style; references follow the main text | `neurips_2026.tex` |
| Page numbers | pages must be numbered (style does this) | `.tex` §4.6 |

### Widths and sizes the venue prints at (for `figtab-repo`)
- Text width is **5.5 in (396 pt)**; a full-width figure or table is at most 5.5 in; two side-by-side panels are ≈ 2.7 in each. The template sample sets figures with `\includegraphics[width=0.8\linewidth]{…}` (`.tex` §margins); any width ≤ `\linewidth` is allowed.
- Table text: not below `\footnotesize` (8 pt); a table that needs smaller type goes to the appendix or is split.
- Figure text: no venue minimum. **Recommendation (not a venue rule):** text in figures ≥ 7 pt at the printed size, the venue's own floor for `\scriptsize`; draw at the printed width so no rescaling shrinks it. A figure must stay readable in grayscale (venue rule: legible in black and white).
- Vector PDF for plots; with Matplotlib set `pdf.fonttype = 42` so fonts are embedded TrueType (the venue rejects Type 3). Verify with `pdffonts` on the built document. Pitfall found in this build: `\texttt` falls back to a bitmap (Type 3) font here; `\renewcommand{\ttdefault}{pcr}` after `\usepackage{microtype}` removes it (checked on a copy; `paper-repo`#6).

## 3. Anonymity (submission mode)
- Everything anonymous, supplementary and code included; violations are desk-rejected. Links must allow anonymous browsing; no acknowledgements at submission; own prior work in the third person (MainTrackHandbook).
- Consequence for the repository: the code deliverable and README must contain no author, institution or world-internal names (e.g. no role or repository names, no personal paths) in what goes into the anonymised ZIP or a linked anonymous repository.

## 4. Required parts besides the body
- **Paper checklist: mandatory**, `\input{checklist.tex}` after references and the appendix; does not count in the 9 pages; papers without it are desk-rejected. Answer `\answerYes{}`/`\answerNo{}`/`\answerNA{}` with a 1–2 sentence justification for each of the 16 items; delete the instruction block, keep the heading "NeurIPS Paper Checklist"; do not edit the questions. A "No" is "typically not grounds for rejection" (reviewer FAQ). Sources: `checklist.tex`, handbook.
- Items that bind this study and where the answer comes from (owner of the fact in brackets):
  - 2 Limitations (a separate Limitations section is encouraged) [report, from the outline's §6];
  - 4/5/6 reproducibility, open access to data and code, setting/details [analysis: scripts, seeds, versions, commands, runtime; the data are public];
  - 7 statistical significance: "Yes" if results carry error bars, confidence intervals or tests *at least for the experiments that support the main claims*, and the checklist asks that the method of computing them is stated [analysis];
  - 8 compute resources: type of workers, memory, time **per individual run and in total**, and whether the project used more compute than is reported (preliminary or failed runs) [analysis];
  - 12 licences of existing assets: UCI datasets (CC BY 4.0), folktables (MIT), ACS PUMS terms, `shap`, scikit-learn etc. [analysis states versions and licences; report writes];
  - 13 new assets, 14–15 human subjects (expected N/A), 9–11 ethics/broader impacts/safeguards [report];
  - **16 LLM usage:** the study is carried out by LLM agents. The handbook requires describing agent/LLM use "in the experimental setup (or equivalent) if it is an important, original, or non-standard component of the approach"; agents cannot be authors; prompt injection is prohibited. Whether and how this paper states it is for `paper-repo` to decide and `internal-review-repo` to check; the venue's rule is as quoted. The venue states no rule for "routine" use beyond: spell-check, grammar, editing aid and basic code assistance need not be documented.
- Broader impacts: no section of that title is required; any societal-impact discussion counts inside the 9 pages if placed in the body.
- Camera-ready only (not part of this delivery's body): funding/competing-interests disclosure (`ack` environment), lay summary.

## 5. Supplementary material
- Text appendices go in the same PDF after the references (no separate appendix PDF; no page limit; "the paper must stand alone without them"). Reviewers are not required to read the appendix or the supplement: **anything a claim rests on must be in the main text** (handbook; `neurips_2026.tex` Appendix A).
- Code and data: one separate anonymised ZIP (`.zip`/`.tgz`/`.gz`) of **at most 100 MB**; it should contain training and evaluation code and a specification of dependencies, ideally self-contained and executable (otherwise explain why). Written appendices do not go in the ZIP. Source: handbook; OpenReview submission form.
- For this task the objective additionally asks the code deliverable to carry environment and versions, data acquisition and data versions, seeds, commands and expected runtime, and which script produces each table and figure. That is the task's requirement; the venue's checklist items 4–6 and 8 ask for the same facts.

## 6. What the reviewers judge
Review form (MainTrackHandbook, "Review Form"; ReviewerGuidelines): Summary; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality**, each rated 1–4 (4 excellent … 1 poor); 3–5 questions; Limitations; **Overall 1–6** (6 Strong Accept, 5 Accept, 4 Borderline accept, 3 Borderline reject, 2 Reject, 1 Strong Reject); Confidence 1–5; ethics flags; formatting concerns (which must not lower the score). Definitions (ReviewerGuidelines):
- Quality: "technically sound? claims well supported? … a complete piece of work or work in progress?"
- Clarity: well written and organised; "enough information for an expert reader to reproduce its results".
- Significance: "impactful for the community? others … likely to use the ideas or build on them?"
- Originality: "does not necessarily require introducing an entirely new method".
- Contribution types (the reviewer picks the reading by type): General, Theory, Use-Inspired, Concept & Feasibility, Negative Results, … Negative Results and Concept & Feasibility face "higher significance and originality bars"; Use-Inspired needs a "real and meaningful" use case. **Not established:** the full text of each type's guidelines was not read by this role; read `https://neurips.cc/Conferences/2026/ReviewerGuidelines` before declaring the study's type in the report. A result of "single run is reliable" or "unreliable" is acceptable to the objective; to a NeurIPS reviewer a null/negative empirical finding is judged by the Negative-Results bars above unless the paper positions itself as an empirical analysis with a constructive output (the diagnostic).
- Checklist: reviewers may consult it; "No" is typically not grounds for rejection; minor overrun by a few lines is not to be penalised, but do not rely on that: the limit is stated as a hard one.

## 7. What cannot be established
- The submission form of NeurIPS 2026 is closed (deadlines passed); form fields were read from the archived invitation only.
- The venue states no minimum type size inside figures, no figure or table count, no reference count, and no limit on main-text sections: these are set below from accepted papers or from page arithmetic, as planning figures.
- Whether a particular contribution type (empirical/negative-result analysis) is read under special bars is stated by the venue only as above; the reviewers' actual scores for this paper cannot be known.

## 8. Budget for what the venue leaves open (planning figures, not venue rules)
Derived in `accepted_papers.md` (10 NeurIPS main-track papers on attribution/explanation/tabular, 2017–2025) and by page arithmetic: at 10 pt on a 5.5 in × 9 in block a page of running text is ≈ 550–600 words, so 9 pages ≈ 5,000 words if there were no floats.

| Part | Budget |
|---|---|
| Abstract | ≤ 220 words, one paragraph (sample 115–223, median ≈ 186); evidence stated in one sentence, headline numbers optional (1 of 10 in the sample) |
| Introduction | ≈ 700–1,000 words (≈ 1.3–1.8 pages) incl. the teaser figure and the contributions list (sample median ≈ 880, range 295–1,423) |
| Related work | ≈ 0.5–0.7 page in the main text; extended version in the appendix |
| Setup/method | ≈ 1.5 pages incl. one setup table |
| Experiments | ≈ 3.5–4 pages |
| Discussion and limitations | ≈ 0.5 page; a separate Limitations section is encouraged by the checklist |
| **Floats in the main text** | **at most 6 (e.g. 4 figures + 2 tables), 7 only if one is a small table.** Sample: 4–8 floats (median 5), figures 2–7 (median 4), tables 0–5 (median 1.5). The outline's "5 figures, 4 tables" (9 floats) is above the sample's maximum and would take ≈ 4–5 of 9 pages; move Table 3 (plain vs tolerance-adjusted flips), Table 4 (comparators) or the hypotheses-verdict table to the appendix unless its claim is carried only by it, in which case merge it into a figure panel. |
| References | unlimited pages; ≈ 35–60 entries (sample 10–67, median ≈ 47); only works actually read, no padding |
| Appendix | no limit; ≈ 10–20 pages is typical for the sample (sample PDFs 10–54 pages total); holds validation of the reimplementation, cost table, per-cell tables, sensitivity rows, full per-case descriptions |

## 9. Figure and table geometry, and the floats of the main text (answer to `venue-repo`#2)
Venue rules are marked **rule**; the rest is a recommendation.
- Text width **5.5 in = 396 pt** (rule: `neurips_2026.sty`). One column, so there is no "column width" other than this; a full-width float is ≤ 5.5 in, two side-by-side panels ≈ 2.7 in each. Text height 9 in, so a float up to ≈ 8 in high fits on a page; a float over ≈ 4 in high costs ≈ half a page of the 9.
- Smallest type: tables **≥ 8 pt** (`ootnotesize`; rule, a table needing less goes to the appendix or is split). Figures: the venue states **no minimum** inside figures; recommended ≥ 7 pt at printed size (the `\scriptsize` floor), drawn at the printed width so nothing is rescaled. Your 5.5 in and ≥ 8 pt are within the rules; 8 pt is the more conservative and is fine if it fits.
- Format: vector PDF is accepted and preferred for plots; the final PDF must hold only Type 1 or embedded TrueType fonts, so set Matplotlib `pdf.fonttype = 42` (rule: no Type 3). Raster images (PNG, ≥ 300 dpi) only for dense scatter; check `pdffonts` on the built document. Grayscale legibility is a rule: encode by marker and line style as well as colour.
- Captions: number and caption below a figure, above a table; table with `booktabs`, no vertical rules; caption in sentence case, with a key take-away message (rule, `neurips_2026.tex`).
- Main-text page limit: **9 content pages including figures and tables**; references, appendix and checklist are outside it (rule). The appendix has no page limit and may hold the per-cell tables, but a claim must rest on what is in the 9 pages: reviewers are not required to read the appendix (rule, handbook).
- Floats: the Outline (rev 6, `story-repo`#4 and #5, settled with `figtab-repo`) fixes **6 floats in the body: Fig 1–5 and one table (Table 2 with Table 1's dataset columns folded in)**; Tables 1-validation, 3, 4, per-cell tables and the hypotheses verdicts (as text) go to the appendix. This meets the venue's only fixed limit (9 pages) and my budget of section 8 (≤ 6); 5 figures is within the accepted sample's range (2–7, median 4), so keep each at ≈ 0.4 page or less (5 figures + 1 table ≈ 2.4 of the 9 pages) and say so to `story-repo` if they do not fit rather than shrink type below the minima above.

## 10. Declared required paths
`venue-artifacts.json` declares, from the names `.forgejo/CODEOWNERS` in `paper-repo` gives (`paper/` report, `code/` and `README.md` analysis):
- `paper/main.tex` (the source, built with `\usepackage{neurips_2026}`; the system builds the PDF, nobody commits it);
- `paper/neurips_2026.sty` and `paper/checklist.tex`, the official kit copied unmodified (`ht-role venue neurips --template DIR`);
- `code/` (the code deliverable: the anonymised ZIP of at most 100 MB is made from it) and `README.md` (the reproduction instructions).
Not declared, because a name for it is not in the CODEOWNERS and the venue does not fix one: the compiled PDF, the ZIP file, a separate results directory.

## 11. What the venue requires of paths (requests to `paper-repo`)
- the PDF built with `\usepackage{neurips_2026}` (no `final`), 9 content pages, checklist included in the same PDF (the current scaffold in `paper/main.tex` still uses the `article` class and `margin=1in`: it must be replaced by the kit before any version is offered);
- the LaTeX sources including `neurips_2026.sty`, `checklist.tex` (kit files copied unmodified);
- the code ZIP ≤ 100 MB, anonymised, plus its README (no author, role or repository names).

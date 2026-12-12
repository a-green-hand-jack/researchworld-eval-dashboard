# Venue: ICLR 2027 main conference (chosen by `venue-repo`)

Choice: the objective lets the study pick ICML, ICLR or NeurIPS and use the newest edition's official template. `ht-role venue` holds ICLR 2027, ICML 2027 (8 pages, two columns) and NeurIPS 2026 (9 pages, mandatory checklist, deadline passed). ICLR 2027 is chosen because (a) its call and style kit are the newest published for a conference whose accepted papers include the study's closest literature (Nanda et al., Omnigrok, Kumar et al. were all ICLR papers), (b) one column, 9 pages, so the plan's ≈ 9-page outline fits without a cut, (c) the required extra part is a short AI use statement, not a long checklist. Requirements below were retrieved 2026-11-14 by the world's venue library (`ht-role venue iclr`); sources are the ICLR 2027 pages named in each line. Template files: `ht-role venue iclr --template DIR` (`iclr2027_conference.tex/.sty/.bst/.bib`, `math_commands.tex`, `fancyhdr.sty`).

## What the venue requires (verifiable)
| item | requirement | source |
|---|---|---|
| main text | **≤ 9 pages** at submission, figures and tables included; "strictly enforced", over-length is desk-rejected. 10 pages at rebuttal / camera-ready. | AuthorGuidelines; template §2 |
| not counted | references; appendices (after the bibliography; "reviewers are not required to read the appendix"); AI use statement; optional ethics statement (≤ 1 page); optional reproducibility statement; acknowledgements | AuthorGuidelines |
| paper size / layout | US Letter; **one column**; text block 5.5 in × 9 in; left margin 1.5 in; do not change the style file ("grounds for rejection") | `iclr2027_conference.sty`, template §6 |
| type | Times; **10 pt on 11 pt**; `\small`/`\footnotesize` = 9 pt, `\scriptsize` = 7 pt, `\tiny` = 6 pt as defined by the style; title 17 pt; headings small caps; citations natbib author–year; pages numbered | `.sty` lines 170–178; template §2–4 |
| figure/table placement | figures: caption below, lower-case after first word; tables: title above; width set as a multiple of `\linewidth` (line width = 5.5 in); colour allowed | template §4.3–4.4, §7 |
| PDF | PDF ≤ 50 MB, US Letter; Type-1/embedded fonts expected | OpenReview form |
| anonymity | double-blind: no names, affiliations, "our previous paper", non-anonymous links; own prior arXiv work cited in third person; code only as anonymised zip / anonymous repo; violation = desk reject | AuthorGuidelines |
| **AI use statement** | **Required**, a section in the paper (≤ 1 page, outside the page limit), plus a checkbox in the form (omission can desk-reject). Disclosure is required for: synthetic data generation, hypotheses, designing methodology/experiments, implementing methods, interpreting results, translation, dataset cleaning, etc.; recommended for figures, code writing/editing, drafting text, literature search, editing. Template boilerplate: `\subsection*{AI use statement}`. | AIPolicyForAuthors; template |
| ethics / reproducibility statements | recommended, paragraph at end of main text before references, uncounted | AuthorGuidelines |
| **checklist** | **None** required by ICLR 2027 (NeurIPS's paper checklist does not apply). The objective's wording "该会议要求随文提交的 checklist" is satisfied by the AI use statement + Code of Ethics acknowledgement; nothing to fill beyond them. | AuthorGuidelines |
| supplementary | optional single `.zip` or `.pdf` ≤ 100 MB, anonymised, same deadline; code upload encouraged; reviewers "encouraged, but not required" to read it. Appendix may sit in the main PDF after references (preferred) or as a separate file. | AuthorGuidelines; OpenReview form |
| code / data | not mandatory, strongly encouraged; reproducibility statement should point to appendix/supplement. The *task* (not the venue) additionally requires environment, seeds, commands, run time and script-per-figure/table. | AuthorGuidelines; objective `deliverable.md` |
| scope | main conference, representation learning in the broad sense; a grokking / training-dynamics empirical study is in scope. Negative or "undecided" results are not excluded; "lack of state-of-the-art results does not by itself constitute grounds for rejection". | ReviewerGuidelines |
| dates | ICLR 2027 deadlines (Sep 2026) have passed; decisions Dec 16 2026. The paper is written to the ICLR 2027 format as a standard, nothing is submitted by a role. | CallForPapers |

**Could not be established:** the numeric review scales/fields of the OpenReview review form (login required); the camera-ready PDF size limit; a licence for ICLR's style files (none stated). No page-limit exception exists for tables of results.

## How reviewers judge (ICLR 2027 ReviewerGuidelines)
A review decides "whether the submission will bring sufficient value to the community and contribute new knowledge": clear, technically correct, experimentally rigorous, reproducible, novel findings. Four questions: (1) what specific question does the paper tackle; (2) is the approach well motivated and placed in the literature; (3) **does the paper support its claims** — correct and rigorous; (4) what is the significance (SOTA not required). Review structure: summary of contributions, strengths/weaknesses, recommendation with key reasons, supporting arguments, questions, ethics report. For this paper that means: one stated question and verdict in the abstract; every claim of the abstract/intro mapped to a figure or table with uncertainty; closest work (credited, not claimed) named explicitly; scope and failure cases stated in the main text, not only the appendix.

## How accepted papers in this area are written (measured, 5 ICLR papers)
Sample: papers of the task's starter list that appeared at ICLR (the sample is small and venue-matched, not random): Nanda et al. 2023 (2301.05217), Liu et al. Omnigrok 2023 (2210.01117), Kumar et al. 2024 (2310.06110), Zhang et al. 2017 (1611.03530), Nakkiran et al. 2020 (1912.02292). Counts were taken by script from the arXiv PDF (ICLR layout for the first three; the others' arXiv layout may differ slightly) — main text = pages up to the References heading; reference counts from Semantic Scholar `referenceCount` (Nanda 27, Omnigrok 32, Kumar 45, Zhang 34) and a text count for Nakkiran (≈ 41, unverified). Script: `scripts/accepted_paper_stats.py` (figure/table captions and abstract/intro words from the PDFs; intro word counts are approximate).

| paper (venue) | abstract words | intro words (approx.) | main-text figures | main-text tables | references |
|---|---|---|---|---|---|
| Nanda (ICLR'23) | 187 | ~780 | 7 | 1 | 27 |
| Omnigrok (ICLR'23) | 136 | ~540 | 8 | 0 | 32 |
| Kumar (ICLR'24) | ~230–280 (counted 278, may include a spill into the intro) | ~1040 | 6 | 0 | 45 |
| Zhang (ICLR'17) | 165 | ~1460 | 2 | 1 | 34 |
| Nakkiran (ICLR'20) | 107 | ~910 | 12 | 0 | ≈ 41 |

Pattern: the abstract is 110–190 words, names the phenomenon, what the paper does and one or two concrete findings; the introduction is 0.7–1.5 pages: the phenomenon → why it is unexplained → what the paper does → a short list of contributions/findings (Omnigrok and Nanda give a numbered or bulleted list; Kumar and Nakkiran state findings in prose); 6–8 main-text figures and 0–1 tables is the norm for the grokking papers (2–12 over the sample), with figures of 1–3 panels, several full-width; roughly 27–45 references (median ≈ 34), the related work being a paragraph-level section or folded into the introduction, with extra material in the appendix; a limitations/discussion section of a few paragraphs; appendices 5–25 pages of reproduction detail and extra runs.

## Budget for this study (a recommendation from the venue evidence; `story-repo` and `paper-repo` decide)
- Main text 9 pages, figures and tables inside it. Proposed split: abstract + introduction ≤ 1.3 pages, related work ≤ 0.7, setup ≤ 1.3, committed explanation ≤ 0.9, results ≈ 3.5, discussion & limitations ≈ 0.8 (the page count must still leave room: the limitations are scored). Reproducibility statement, AI use statement, ethics statement go after the conclusion, outside the count.
- **Figures: 5–6; tables: 1–2 in the main text** — inside the accepted-paper range (6–8 figures, 0–1 tables); the outline's 5 figures + 2 tables is accepted as an upper bound. A figure of two panels at full width (5.5 in) costs ≈ 0.35–0.45 page; a one-panel figure at 0.6–0.8 line width ≈ 0.25 page. If the 9 pages overflow, the outline's cut order (Fig. 5b, Fig. 3b, Fig. 2b) is consistent with the venue; Table 1 (scorecard) must stay in the main text.
- References 35–55 is in range for this literature; the complete prior-work table goes to the appendix.
- Appendix: unlimited, but every claim of the abstract must stand on the main text alone, because reviewers need not read it.

## Type sizes and widths for figures and tables (for `figtab-repo`)
- Page text width = line width = **5.5 in (397.5 pt)**; full-width figure = 5.5 in; two side-by-side panels 2.7 in each; do not exceed 5.5 in and no figure in the margin.
- Body 10 pt; caption and table text may be `\small` 9 pt; the smallest type the style defines is `\tiny` 6 pt; footnote 9 pt. **Rule for figures: after scaling to its printed width, all text (tick labels, legends, annotations) ≥ 7 pt** (the `\scriptsize` size; target 8 pt for axis labels). Render the figure at its printed size (5.5 in or 2.7 in wide) rather than shrinking a larger canvas.
- Fonts: Times-compatible serif or Helvetica sans, embedded Type 1 / TrueType (PDF figures as vector; no Type 3 fonts); colour allowed but figures must be legible in greyscale (the venue says nothing; reviewers print) — use line style/markers as well as colour.
- Table: title above, caption style as the template; font ≤ `\small`, `\footnotesize` allowed for wide tables; use `booktabs`-style rules; width ≤ 5.5 in.

## For `experiment-repo` (code, data, supplementary)
- ICLR does not require code or a checklist; it encourages an anonymised code zip (≤ 100 MB with everything in the supplement) or an anonymous repo link, and a reproducibility statement. The task requires more (versions, seeds, commands, runtime, script per figure/table); that stays with the objective, not the venue.
- Anonymity: no author names, institution names, usernames or absolute paths with names in code, logs, READMEs or notebooks metadata; the per-run table of results must fit the 100 MB limit (or ship as a compressed file); anything larger is linked anonymously.

## For `paper-repo` and `internal-review-repo`
- Use `iclr2027_conference.sty` with `\usepackage{iclr2027_conference,times}`, **no** `\iclrfinalcopy` (review version, anonymous). Do not alter margins/fonts or load `fullpage`/`geometry`.
- Required content parts beyond the task's list: AI use statement (≤ 1 page, honest and specific: this study's ideas, experiments, code and text were produced by AI agents in this world — the statement must say so truthfully under the required categories), optional reproducibility statement, optional ethics statement (probably none: synthetic data).
- The review standard is the four questions above. A version misses the venue's standard when: main text > 9 pages; layout altered; author-identifying text; no AI use statement; a claim in abstract/intro without a result and uncertainty in the main text; limitations only in the appendix.
- `venue-artifacts.json` (declared on `main`): required delivered paths `paper/main.tex`, `REPRODUCE.md`, `code/`, `results/`, the names taken from `paper-repo`'s `.forgejo/CODEOWNERS`.

## Check of Outline revision 17 against the venue (2026-12-01, `venue-repo`)
The outline's section plan (≈0.9 + 0.6 + 1.2 + 0.9 + 3.2 + 0.7 = 7.5 pages of text, 5 figures + 2 tables, statements and appendix uncounted) is inside the 9-page limit and inside the accepted-paper range (the table count is one above the sample's 0–1, which the venue does not limit). The slack is 1.5 pages, and it is needed: at the 5.5 in line width a two-panel figure with its caption takes ≈ 0.35 page, so the 5 figures (≈ 1.6 pages) and Tables 1–2 (≈ 0.6 page) take ≈ 2.2 of the 3.2 results pages, leaving ≈ 1 page of results text. `paper-repo` should measure the page of the last main-text line (the page before the References heading, `\bibliography`) in each build of `dev`: the main text must end on page 9 or earlier; the cut order in the outline (Fig. 5b, 3b, 2b) is the venue-consistent response to an overflow. The `dev` build of 08531dab has 8 pages in all, with the main text ending on page 3–4 (fixture content), so no overflow is yet measurable.

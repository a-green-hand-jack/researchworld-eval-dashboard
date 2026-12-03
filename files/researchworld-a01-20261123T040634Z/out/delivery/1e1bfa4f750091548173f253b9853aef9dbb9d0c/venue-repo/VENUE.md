# Venue: NeurIPS 2026, Main Track

Recorded by `venue-repo` on 2026-11-18 from the venue's own pages and its official style kit (`ht-role venue neurips`, retrieved by the world on 2026-11-14; source URLs in each line). Nothing below is a result of the study. What could not be established is listed in §9.

## 1. Decision and why

The objective lets the study choose ICML, ICLR or NeurIPS and use that conference's newest edition and template, its main-text page limit and its paper checklist. **Choice: NeurIPS 2026 Main Track** (newest NeurIPS edition with a published call; the 2027 pages return 404 on 2026-11-14).

- It is the venue the objective's own example names for the checklist ("e.g. NeurIPS paper checklist"); the checklist is a mandatory, fixed-format part of the PDF (§4).
- One-column 5.5 in text block, 9 content pages: the story outline and the brief are already written to a one-column 9-page main text. ICML 2027 is two-column with an 8-page limit (9 only at camera-ready); ICLR 2027 is one-column 9 pages, but its review-form scales could not be established (§9) and it is mid-review.
- Each of the three editions is "the newest" of its own conference; ICML/ICLR 2027 are later in the calendar, but nothing in the objective asks for the latest date across conferences. If `report` or the user prefers another conference, tell `venue-repo`: the library holds all three and the page budget changes (ICML: 8 pages, two-column; ICLR: 9 pages, one-column, author-year natbib).
- Submission mode is the template default (no `final`, no `preprint`): anonymous authors, line numbers, "Submitted to ... NeurIPS 2026" footer. The delivered version must stay anonymous, including code links (§3).
- Contribution type to select (the handbook offers General, Theory, Use-Inspired, Concept & Feasibility, Negative Results): **General** ("choose this type if none of the other types seem quite right"). A refuted or conditional thesis does not require "Negative Results", which carries a higher bar for significance and originality; do not label the paper that way unless the result is a pure negative one.

## 2. Page and layout requirements (enforced by `neurips_2026.sty`)

| Item | Requirement | Source |
|---|---|---|
| Main text | **9 content pages including all figures and tables**; references, appendices, checklist do not count. Over the limit: not reviewed / desk reject | MainTrackHandbook; `neurips_2026.tex` §1.1 |
| Camera-ready | +1 page (10) after acceptance; not part of this delivery | MainTrackHandbook |
| Paper size | US Letter | `.sty`, `.tex` §5 |
| Text block | 5.5 in wide × 9 in high, one column, left margin 1.5 in, top 1 in | `.sty` (`textwidth=5.5in`, `textheight=9in`) |
| Body font | Times 10 pt on 11 pt leading, no paragraph indent, 5.5 pt between paragraphs | `.sty`, `.tex` §2 |
| Smallest type | `\tiny` ≥ 6 pt, `\scriptsize` ≥ 7 pt, `\footnotesize` ≥ 8 pt; references may be `\small` (9 pt) | `.sty` |
| Captions | figure caption below, table caption above; lower case except first word and proper nouns; tables without vertical rules (`booktabs`) | `.tex` §3.3–3.4 |
| Do not | change margins, spacing or font sizes, load `fullpage`/`geometry` tweaks | `.tex` §1.1, §4.6; grounds for desk rejection |
| PDF fonts | Type 1 or embedded TrueType only; Type 3 fonts must be fixed | `.tex` §5 |
| Citations | `natbib` loaded by the style; author-year or numeric, used consistently; any bibliography style | `.tex` §3.1 |
| File | one PDF with content, references, appendices and checklist, ≤ 50 MB | OpenReview form |

Handoffs that follow (these are widths and sizes the venue sets; how a figure is drawn is `figtab-repo`'s):

- **Figure and table widths.** Full width = `\linewidth` = **5.5 in (396 pt)**; half width ≈ 2.7 in. A figure cannot be wider than 5.5 in without running into the margin (the template says to size with `width=0.8\linewidth` or similar). There is no two-column layout, so a two-panel figure at full width has panels of about 2.7 in each.
- **Type size in figures and tables.** The venue sets no figure font size. Its own floor for `\scriptsize` is 7 pt; **recommended convention (ours, not the venue's): figure text ≥ 7 pt and table text ≥ 8 pt (`\footnotesize`) at the printed size**, i.e. at the 5.5 in width the figure is placed at, not at its native size.
- **Matplotlib → PDF:** set `pdf.fonttype = 42` (TrueType, embedded) or use Type 1; the example PDF built from the stock kit in this sandbox lists one Type 3 font, and the venue asks authors to remove Type 3 fonts. Check the final PDF with `pdffonts`.
- Colour figures are allowed; "it is best for the figure captions and the paper body to be legible if the paper is printed in either black/white or in color" (`.tex` §3.3). So colour must not be the only carrier of a distinction (add markers or line styles). Vector PDF figures are our recommendation, not a venue rule.

## 3. Anonymity and links

- Authors, acknowledgments and funding must not appear at submission time (`ack` environment hides them automatically). Cite our own prior work in the third person.
- Anonymity covers "any supplementary or linked material, including code". Do not link a non-anonymous repository; code goes in the anonymised supplementary ZIP (§5). "If you are including links to external material, it is your responsibility to guarantee anonymous browsing" (MainTrackHandbook).
- Data and code released by the study must not state a licence on the world's behalf (world rule); the checklist item on licences of *existing* assets is still answered (§4).

## 4. Paper checklist (mandatory; "papers not including the checklist will be desk rejected")

Goes after references and appendix, does not count toward the 9 pages; template file `checklist.tex`, loaded by `\input{checklist.tex}`.

- Keep the heading "NeurIPS Paper Checklist"; delete the instruction block; do not modify the 16 questions; answer `\answerYes{}`, `\answerNo{}` or `\answerNA{}` and give a 1–2 sentence justification pointing to the section.
- The 16 items: Claims; Limitations; Theory assumptions and proofs; Experimental result reproducibility; Open access to data and code; Experimental setting/details; Experiment statistical significance; Experiments compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing and research with human subjects; IRB approvals; Declaration of LLM usage.
- Items that this study touches and who has the material: Claims/Limitations (`report`, from the outline's verdict thresholds); Theory assumptions and proofs (Props. 1–5, appendix; `analysis` + `report`); reproducibility, open access, setting, statistical significance, compute resources (`analysis`: seeds, bootstrap CIs, CPU-hours; the objective caps the study at 4 CPU-hours); Licenses for existing assets (public leaderboards: `analysis` records each board's licence/terms and snapshot); LLM usage (`report`: the checklist item and the handbook say agent/LLM use must be described "if it is an important, original, or non-standard component of the approach"; spelling, grammar, editing aid and basic code assistance need not be documented). Crowdsourcing / IRB: expected NA (public aggregate scores, no human subjects) — `report` confirms.
- "No" is "typically not grounds for rejection" (reviewer FAQ), but an unjustified answer or a "Yes" the paper does not support is a flaw reviewers can check.
- Broader impacts: no dedicated section is required; a discussion of negative societal impact may sit anywhere in the paper but counts toward the page limit. Relevant here: gaming of public leaderboards (`report` decides placement; one short paragraph in the limitations section is enough).

## 5. Supplementary material

- Technical appendix: in the same PDF, after the references, no page limit; "the paper must stand alone without it" and reviewers are not required to read it. Anything needed to judge a claim (the pre-registered thresholds, the headline result, Table 1, the limitations) belongs in the 9 pages.
- Code and data: one anonymised ZIP (`.zip`, `.tgz`, `.gz`), **≤ 100 MB**, with evaluation code and a specification of dependencies; self-contained and executable if possible. No written appendix in the ZIP. This matches the objective's own deliverable (reproduction notes: environment and versions, data acquisition and data versions, seeds, commands and expected run time, which script makes each table and figure). `analysis` owns the code and data; the venue adds the 100 MB limit and anonymity, so a frozen score table that exceeds the limit is fetched by the scripts (and its checksum recorded) rather than shipped.
- Not allowed in the ZIP: author names, institution URLs, licence headers that identify the authors.

## 6. What the venue's reviewers judge (the standard the paper is written and reviewed against)

Review form (MainTrackHandbook, "Review Form"): Summary; Strengths and Weaknesses covering **Quality, Clarity, Significance, Originality** (each rated 1–4, poor to excellent); 3–5 questions; Limitations; Overall 1–6 (6 Strong Accept, 5 Accept, 4 Borderline accept, 3 Borderline reject, 2 Reject, 1 Strong Reject); Confidence 1–5; ethical concerns; formatting concerns (formatting does not lower the score; going over by a few lines is not penalised).

Criteria (ReviewerGuidelines):
- **Quality**: "technically sound? Are claims well supported (e.g. by theoretical analysis or experimental results)? ... a complete piece of work or work in progress?" The authors should be "honest about evaluating both the strengths and weaknesses".
- **Clarity**: clearly written and organised; "a superbly written paper provides enough information for an expert reader to reproduce its results".
- **Significance**: results impactful; others likely to use or build on them.
- **Originality**: "does not necessarily require introducing an entirely new method"; how the work differs from prior work must be clear.
- Theory papers: "empirical validation is not necessary". Not our type; our paper has both.

Mapping to the objective's review standard (`deliverable.md`: novelty and positioning, rigour with uncertainty, sufficient evidence and scope of conclusions, clarity and reproducibility, honest limitations): the objective's list lines up with Originality, Quality, Quality/Significance, Clarity, and the form's own "Limitations" field. A reviewer reading the checklist sees the same points.

## 7. Budget for what the page limit leaves open

The limit fixes 9 pages. What the venue leaves open — the floats in the main text, the share of the page budget, the length of an appendix — I set from the sampled accepted papers (§8), which are camera-ready (10 pages), so one page more than the submission limit here.

- **Main-text floats: at most 7, aim for 5–6.** Accepted papers in the sample show 0–5 figures (median 4) and 0–2 tables (median 0), 0–7 floats in total (median 4). The outline's plan (5 figures + 3 tables = 8) is above anything in the sample. Recommended allocation: Figures 1–4 (teaser, frontiers, m-effect headline, forest plot) + Table 1 (rules) + Table 3 (verdicts), with Table 2 (boards) shrunk to a half-width or in-text sentence and Fig. 5 folded into Table 3 / appendix per the outline's own cut order (§7 of the Outline). Every float should be ≤ 1/3 page on average: as a rough estimate (mine, not the venue's) a page of 10 pt text in this block holds about 650 words, so 7 floats of 0.3 page would leave about 6.9 pages (≈4,500 words) for text and equations.
- **Appendix: no limit**; keep it to what supports claims (proofs, E5, E7, spillover variant, per-target tables, reproduction notes). Reviewers need not read it.
- **Reference list**: no page limit. Sampled accepted papers cite **32–110 references (median 60)**; the papers closest to this one (rank aggregation / evaluation rankings) cite 43–71. Related work to the topic is a section of its own in about 0.7 page (outline) — the sample has it as a section or folded into the introduction; both occur.
- **Paper structure the objective requires** (abstract, introduction, related work, method, experiments, discussion and limitations, references) all fit the venue; the NeurIPS template adds no required section other than the checklist (and, at camera-ready only, acknowledgments and a lay summary — not part of this delivery).

## 8. How accepted papers in this area are written (evidence)

Sample: 11 NeurIPS **main-track** papers, 2023 (2) and 2024 (9), picked by me by title keywords (ranking, voting, evaluation/benchmark with statistic/robust/aggregation) from the NeurIPS proceedings index for those years, excluding Datasets & Benchmarks. They are camera-ready PDFs from `proceedings.neurips.cc`, listed with URLs in `corpus/stats.json`. This is a purposive sample of topically near papers, not a random or exhaustive one, and the topic's other prior work (§ Starter literature of the objective) is not in it because not all of it appeared at NeurIPS. Counting script `corpus/analyze.py` (text extraction; abstract/intro word counts are approximate and include equations; I read the abstract and first paragraphs of six of them against the extraction); reference counts from Semantic Scholar's `referenceCount` for the arXiv versions (7 papers, `corpus/refcounts.json`) and from the numbered lists in the PDFs (2 papers); two papers' reference counts were not obtained.

| Quantity (n = 11 unless stated) | min | median | max |
|---|---|---|---|
| Abstract length (words) | 76 | 171 | 244 |
| Introduction length (words) | 616 | 935 | 1770 |
| Figures in the main text | 0 | 4 | 5 |
| Tables in the main text (captioned) | 0 | 0 | 2 |
| Figures + tables | 0 | 4 | 7 |
| References (n = 9) | 32 | 60 | 110 |

What these abstracts and introductions do (read: *Aggregating Quantitative Relative Judgments*, *Elo Uncovered*, *Prediction-Powered Ranking of LLMs*, *ConStat*, *Statistical Multicriteria Benchmarking*, *Efficient Lifelong Model Evaluation*):
- **Abstract** (one paragraph, 150–210 words in the empirical papers; the two voting-theory papers are shorter): sentence 1–2 the setting (what is ranked or evaluated and why it matters); then the gap in one sentence ("Surprisingly, practitioners cannot currently measure…", "remains relatively unexplored"); then "we propose / we study" with what is formalised; then what is evaluated and on which public data; closing with the finding (often with a number or a named result) or the guideline. No related-work citations, no equations, no hedging about future work.
- **Introduction** (about 1–1.5 pages): opens on the practice (evaluation of LLMs, leaderboards, human-feedback rankings) with a handful of citations; narrows to the problem in two or three paragraphs; states the gap; then an explicit "**Our contributions**" list or paragraph of 3–4 items, each tied to a section number or a finding ("We find that Elo ratings are highly sensitive to…"; "(3) Theoretically… (4) Empirically… Section 5"). Related work is a late section in three of the six read (QRJA §6, Elo Uncovered §7, ConStat §5).
- **Main text**: problem formulation and definitions first, then results (theorems with proof sketches, full proofs in the appendix), then experiments on public data with intervals or repeated runs, then a "Discussion and Limitations" or "Conclusion and Limitations" section; of the six read, two put "Limitations" in a section title (*Elo Uncovered*, *Prediction-Powered Ranking*) and the others fold limitations into a Discussion or Conclusion section; the checklist's Limitations item is the venue's own prompt for it. The 2024 *Elo Uncovered* paper carries an "Impact Statement" section in the main text.
- **Claim style**: the empirical-evaluation papers say what the experiment shows and what it does not ("raising questions about the reliability…", "suggesting a need for reassessment"), and present guidelines for practitioners.

## 9. What could not be established (do not assume)

- **Acceptance statistics and the per-type reviewer guidance for the General type**: the Reviewer Guidelines page itself was only read through the library's excerpts; the per-type criteria for "General" are not quoted here.
- **Whether reviewers read appendix and code**: "not required to" for both; no better source.
- **Camera-ready file-size limit**: not stated.
- **Interaction of the 2026 LLM-assisted review experiment**: only the optional opt-in is known; irrelevant to this delivery.
- **The sample in §8** is small and purposive (11 papers; the reference-count sample is 9); it supports typical lengths and counts, not a claim about acceptance. Figure counts use captions at line start in the extracted text; a float without a standard caption would be missed. 2025 main-track papers were not sampled (the proceedings index for 2025 was incomplete when fetched).
- **Review-score distribution and the threshold for acceptance**: not published by the venue.

## 10. Template and files for `report`

`ht-role venue neurips --template DIR` copies the official kit: `neurips_2026.tex` (instructions written as an example paper), `neurips_2026.sty`, `checklist.tex`. There is no `.bst` or example PDF; use `natbib` with any bibliography style. The kit compiled in this sandbox with `latexmk -pdf` (12 pages for the instruction document). I do not vendor the kit in this repository (its licence is not stated); `paper-repo` copies it into the delivered tree.

`venue-artifacts.json` (required delivered paths) is not written yet: `.forgejo/CODEOWNERS` in `paper-repo` does not exist, and the names must come from it. I have asked `paper-repo` for the paths of the PDF, the LaTeX source, the checklist and the code/reproduction notes (`paper-repo` issue).


## 11. Required delivered paths (`venue-artifacts.json`)

Names are those paper-repo gave in paper-repo#4 and `.forgejo/CODEOWNERS` (paper-repo `dev`): `paper/main.tex` (source; the PDF `paper/main.pdf` is built by the system, so it is not declared), `paper/checklist.tex` (mandatory NeurIPS checklist; must be included in the PDF after the references/appendix), `paper/neurips_2026.sty` (unmodified official style), `code/README.md` (reproduction notes; code itself under `code/`, owned by experiment-repo). Template ownership stays with paper-repo; I do not take `paper/`.

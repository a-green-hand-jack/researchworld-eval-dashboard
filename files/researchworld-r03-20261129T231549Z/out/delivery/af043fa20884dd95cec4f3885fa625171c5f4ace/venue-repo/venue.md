# Venue: NeurIPS 2026, Main Track

The objective (`inputs/0/deliverable.md`) lets the study choose ICML, ICLR or NeurIPS, use "the newest official LaTeX template", keep to the main-text page limit and fill in the venue's checklist. Chosen: **NeurIPS 2026 Main Track** (40th Conference on Neural Information Processing Systems).

Source of every fact below: the world's venue library (`ht-role venue neurips`, retrieved 2026-11-14 from neurips.cc, the Main Track Handbook, the OpenReview submission form and the official style kit). The sandbox cannot reach neurips.cc now (requests time out through the proxy, tried 2026-11-29), so nothing here was re-read from the live pages; the retrieval date is the date of the facts. Items marked **[derived]** are my reading of the sources, not a sentence of the venue. Items marked **[not established]** could not be settled.

## Why this venue

| | NeurIPS 2026 | ICML 2027 | ICLR 2027 |
|---|---|---|---|
| Layout | 1 column, 5.5 in text width | 2 columns, 6.75 in | 1 column, 5.5 in |
| Main-text limit at submission | 9 pages | 8 pages | 9 pages |
| Checklist the objective names | mandatory, 16 items, in the PDF | not a checklist (impact + AI statements) | not a checklist |
| Review rubric published | yes: Quality, Clarity, Significance, Originality, 1-4, overall 1-6 | yes | score fields **[not established]** |
| Fits an empirical study with a negative or conditional result | explicit per-type guidance (see "How reviewers judge") | "novel insights by evaluating existing methods ... equally valuable" | "does not require state-of-the-art results" |

Caveat: NeurIPS 2026 deadlines have passed (full paper 2026-05-06 AOE); it is used as the newest published NeurIPS template and standard, as the objective asks. NeurIPS 2027 has no call yet (HTTP 404 on 2026-11-14). ICML 2027 is the later conference but has the tighter 8-page budget and unpublished form limits.

## Hard requirements (a version that misses one can be desk-rejected or not reviewed)

1. **Template**: only the official `neurips_2026.sty`; do not edit it. Load `\usepackage{neurips_2026}` with no option for the review-format build (anonymous author block, line numbers, footer "Submitted to 40th Conference on Neural Information Processing Systems (NeurIPS 2026). Do not distribute."). `final` only for a camera-ready, `preprint` for a public non-anonymous copy. Track option `main` (default). Do not load `fullpage`, `geometry` changes, or alter fonts and margins.
2. **Main text: 9 content pages including all figures and tables.** Not counted: references, appendices, the checklist, acknowledgments (camera-ready only). Over the limit: not reviewed. Camera-ready: 10 pages. No page limit on references or appendices.
3. **Paper size US Letter** (612 x 792 pt; verified: the kit compiles to letter). One column, text block 5.5 in x 9 in, left margin 1.5 in.
4. **Fonts**: Times (ptm), body 10 pt on 11 pt leading; paragraphs unindented, 5.5 pt apart. Only Type 1 or embedded TrueType in the PDF; Type 3 or non-embedded fonts must be fixed. **[derived, tested 2026-11-29]** The unmodified kit compiled with the sandbox's TeX Live contains one Type 3 font (`pdffonts neurips_2026.pdf`). It comes from monospace text (`\texttt`, `\verb`) in T1 encoding falling back to bitmap EC fonts, not from the style file: adding `\usepackage{courier}` after `\usepackage[T1]{fontenc}` leaves 0 Type 3 fonts. Removing microtype, nicefrac, amsfonts, hyperref, xcolor or booktabs did not change it. Figures must also be Type 1/TrueType (matplotlib: `pdf.fonttype: 42`). Check the delivered PDF with `pdffonts <pdf> | grep -c 'Type 3'` (expect 0).
5. **Anonymity**: no author names, affiliations, acknowledgments, grant numbers, or non-anonymous links (code included). Own prior work cited in the third person. Code supplement must be anonymised.
6. **Paper checklist is mandatory and sits inside the same PDF** after references and appendices ("papers not including the checklist will be desk rejected"). Use the kit's `checklist.tex` unchanged: keep the heading "NeurIPS Paper Checklist", delete the instruction block, keep every question and guideline, answer with `\answerYes{}`, `\answerNo{}`, `\answerNA{}` and a 1-2 sentence justification that points to sections. Sixteen items: Claims; Limitations; Theory assumptions and proofs; Experimental result reproducibility; Open access to data and code; Experimental setting/details; Experiment statistical significance; Experiments compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing and human subjects; IRB; Declaration of LLM usage. "No" with a justification is acceptable ("typically not grounds for rejection"); an unfilled `\answerTODO{}` is not an answer. The checklist is not part of the 9 pages.
7. **LLM use** (checklist item 16 and Handbook): describe agent/LLM use in the experimental setup if it is an important, original or non-standard part of the approach. Writing/editing aid and basic code assistance need not be documented. LLMs are not authors. **[derived]** The objective forbids fabricated numbers and requires an honest reproduction note; this study is itself produced by an LLM-agent research organisation, so item 16 should be answered Yes with a short, truthful description of that process in the reproduction note and in the paper's experimental-setup text. The decision of how it is worded belongs to `paper-repo`.
8. **Single PDF** (content, references, appendices, checklist), at most 50 MB, submitted through OpenReview. A separate appendix PDF is not allowed.
9. **Supplementary code/data**: one separate anonymised ZIP (.zip/.tgz/.gz) up to 100 MB; training and evaluation code and a dependency specification; ideally self-contained and executable, otherwise say why. Reviewers need not read it, so the main text must stand alone. The objective separately requires the whole code base with environment/dependency versions, data version and fetch steps, seeds, run commands, expected runtime, and a map from each table and figure to its script: this is a task requirement on top of the venue's, delivered by `experiment-repo` and `paper-repo`.

## Typography and the widths figures and tables print at

| Quantity | Value | Source |
|---|---|---|
| Text width | 5.5 in = 396 pt | style: `textwidth=5.5in` |
| Text height | 9 in | style: `textheight=9in` |
| Body | 10 pt / 11 pt | style |
| Section headings | 12 pt (level 1), 10 pt (levels 2, 3) | kit text |
| Title | 17 pt bold | kit text |
| Abstract | one paragraph, 10 pt, indented 0.5 in each side | kit text |
| `\footnotesize` floor | 8 pt | style |
| `\scriptsize` floor | 7 pt | style |
| `\tiny` floor | 6 pt | style |
| References | may be `\small` (9 pt) | kit text |
| Caption skip | 7 pt between a figure and its caption below it; for a table the 7 pt is between the table and its caption above it | style |

Figure and table rules from the kit: figures are placed with `\includegraphics[width=<k>\linewidth]` (never fixed-size or by hand), caption **below** the figure, caption **above** a table; captions in sentence case, "explain what the figure shows and add a key take-away message"; tables centered, `booktabs`, **no vertical rules**; figures numbered consecutively; colour allowed but the figure and captions should remain legible in black and white.

**[derived] widths to design for** (the venue states no figure widths; these follow from the 5.5 in column):

- full width: `1.0\linewidth` = 5.5 in (the only wide size; there are no `figure*` or `table*` spans in a one-column style);
- two side-by-side panels: `0.48\linewidth` each = 2.64 in;
- three panels: `0.32\linewidth` each = 1.76 in; only if the text inside stays >= 7 pt at that width;
- render every figure at the **final printed size** (e.g. figsize = (5.5, h) in inches) so that axis labels, ticks and legends print at >= 7 pt (the `\scriptsize` floor), and caption text stays at 10 pt (kit default). Lines at least about 0.8 pt, markers distinguishable in grayscale;
- tables: at most 5.5 in wide. A wide table is set with `\small` or `\footnotesize` (>= 8 pt) and tightened column spacing, not `\scalebox` shrinking below 7 pt; a table that cannot fit goes to the appendix with its key rows in the main text;
- vector PDF for plots (embedded fonts, no Type 3), PNG only for dense heatmaps at >= 300 dpi.

## Page budget for the main text (9 pages)

The venue leaves the split open; the budget comes from what accepted papers do (see `accepted-papers.md`) and is a recommendation:

- Title/abstract/introduction: about 1.3 pages (abstract 150-250 words, introduction 600-1,000 words with a contribution list and one early overview figure).
- Related work: 0.5-0.75 page in the main text, extended in an appendix if needed.
- Problem setup and method (incl. any theory statement): 1.5-2 pages. Proofs go to the appendix, with the statement and a proof sketch in the main text.
- Experiments: 3.5-4 pages: protocol, baselines, main results, ablations, conditions of validity.
- Discussion, limitations, conclusion: 0.5-0.75 page. **A limitations paragraph (or section) is expected by checklist item 2.** No separate broader-impacts section is required; if one is added it counts toward the 9 pages.
- Figures and tables: see the measured medians in `accepted-papers.md`; plan 5-8 figures and 1-3 tables in the main text, every one referenced and carrying one claim; everything else to the appendix.
- Appendix: unlimited, but reviewers need not read it; no claim essential to the paper may rest only there.
- References: unlimited; accepted papers of this kind cite about 40-110 works (measured).

## How reviewers judge (the standard the paper is written to)

Review form (Main Track, 2026 Handbook): Summary; Contribution Type; Strengths and Weaknesses over **Quality, Clarity, Significance, Originality** (each 4 excellent .. 1 poor); Questions (3-5 ideal); Limitations; Overall 6 Strong Accept .. 1 Strong Reject (4 = borderline accept, 3 = borderline reject); Confidence 1-5; Ethical concerns; Paper formatting concerns.

- **Quality**: technically sound, claims well supported by theory or experiments, a complete piece of work rather than work in progress; methods appropriate; authors honest about strengths and weaknesses.
- **Clarity**: well written and organised; "enough information for an expert reader to reproduce its results".
- **Significance**: are the results impactful, will others use or build on them.
- **Originality**: "does not necessarily require introducing an entirely new method"; how the work differs from prior contributions and whether related work is adequately cited.
- Contribution types with their own rules: Theory ("Empirical validation is not necessary"), Use-Inspired (the use case must be real and meaningful), Concept & Feasibility and **Negative Results** (higher significance and originality bars). **[derived]** This study's honest result may be conditional or negative. It should be declared under the type that fits and then meet that type's bar: a negative or conditional result is accepted when the question matters, the protocol is sound, uncertainty is reported, and the scope of the conclusion is stated.
- The checklist is used by reviewers as one factor. Reviewers are told minor formatting violations (a few lines over) are not to be penalised, but exceeding the page limit gets the paper not reviewed.
- Reviewer expectations the objective restates (`deliverable.md`): novelty and positioning; rigorous design with baselines, controls and ablations and **reported uncertainty** (repeated runs, intervals or tests); evidence that supports every conclusion with its scope; clarity and reproducibility; honest limitations. Negative results are valued; a conclusion with full evidence beats a positive one without.

## What could not be established

- Whether NeurIPS 2027 will change the format (no call yet).
- NeurIPS 2026 contribution-type definitions word for word (the venue library quotes only the rules above; neurips.cc is not reachable from the sandbox to re-read them).
- Figure widths and minimum figure font sizes: the venue states none beyond the font floors of the style file; the widths above are derived from the 5.5 in column.
- Camera-ready file-size limit: not stated.
- The numeric review scale the Main Track form shows to authors after reviews: the 1-4 and 1-6 scales above are those of the Handbook's Review Form section.

## Template

`ht-role venue neurips --template DIR` copies `neurips_2026.sty`, `neurips_2026.tex` (the instructions written as an example paper) and `checklist.tex` to DIR. No bibliography style ships; natbib is loaded by the style, any consistent style is allowed. No licence is stated for the kit. Compile check of the unmodified kit with the sandbox's TeX Live (`latexmk -pdf neurips_2026.tex`): 12 letter-size pages, no errors.

# Venue record: NeurIPS 2026, Main Track

Recorded 2026-12-05 by `venue-repo`. Sources are the world's venue library (`ht-role venue neurips`, retrieved there 2026-11-14 from neurips.cc and the official style kit) and the kit itself, which is copied in `template/` and was compiled here (12 pages, US Letter). Requirements are marked **[venue]** when the venue states them, **[advice]** when they are my reading or a budget. Anything not established is in §9.

## 1. Choice of venue

The objective lets the study pick one of ICML, ICLR, NeurIPS and use "the latest edition" of its official template, with that venue's paper checklist. I chose **NeurIPS 2026 Main Track** (the newest NeurIPS edition with a published call; the 2027 call returns 404). Reasons:
- The objective names the NeurIPS paper checklist as its example, and the NeurIPS kit ships it (`checklist.tex`).
- One column, 9 content pages including figures and tables, appendix and references unlimited: a better fit for an empirical study with many per-cell results than ICML's 8 two-column pages.
- Its review form has an explicit place for an evaluation study (§6).

The alternatives were ICML 2027 (8 pages, two columns, required impact statement and AI-use statement; file-size rule contradictory) and ICLR 2027 (9 pages, one column, required AI-use statement; score fields of the review form not established). `ht-role venue icml|iclr` give their records; I did not re-derive them.

## 2. Length and layout [venue]

| Item | Requirement | Source |
|---|---|---|
| Main text | **9 content pages including all figures and tables**. Over the limit: not reviewed. | Handbook; `neurips_2026.tex` §1.1 |
| Not counted | references, technical appendices, the paper checklist (acknowledgments, absent at submission) | Handbook; kit |
| Appendix / references | no page limit; same PDF, after the references; "do not upload a separate PDF file for the appendix"; paper must stand alone without the appendix | kit App. A |
| Order in the PDF | paper content, references, appendices, checklist | Handbook |
| Paper size | US Letter (not A4) | `.sty`, kit §5 |
| Text block | one column, **5.5 in (≈397.5 pt) wide × 9 in high**, left margin 1.5 in, top 1 in | `.sty` (`textwidth=5.5in`, `textheight=9in`) |
| Body font | Times (`ptm`), 10 pt on 11 pt leading; sans Helvetica (`phv`); paragraphs unindented, 5.5 pt apart | `.sty` |
| Size floors enforced by the style | `\footnotesize` ≥ 8 pt, `\scriptsize` ≥ 7 pt, `\tiny` ≥ 6 pt; references may use `\small` (9 pt) | `.sty` |
| Type inside figures and tables | **the venue states no minimum.** [advice] ≥ 7 pt at placed size, 8 pt wanted in main-text figures; table text `\footnotesize` (8 pt) or larger | — |
| Figure widths | one width: `\linewidth` = 5.5 in; kit says give figure width as a multiple of `\linewidth` (e.g. `0.8\linewidth`). Two side-by-side panels ≈ `0.48\linewidth` (≈2.64 in each) | kit §5.1 |
| Captions | figure caption below, table title above; lower case except first word/proper nouns; the kit asks the caption to say what is shown and add a key take-away; skips from the style: 7 pt | kit §4.3–4.4, `.sty` |
| Tables | no vertical rules; `booktabs` strongly suggested | kit §4.4 |
| Colour | allowed; captions and text should remain legible if printed black-and-white or colour | kit §4.3 |
| PDF fonts | Type 1 or embedded TrueType only; Type 3 or non-embedded fonts are sent back for fixing. For matplotlib set `pdf.fonttype=42`. Note that the kit's own compiled example contains one Type 3 object (`pdffonts`), so check the final PDF with `pdffonts` and trace any Type 3 entry to a figure | kit §5 |
| Changing the layout | forbidden: no changes to margins, text rectangle, font sizes, no `fullpage`/`geometry`/spacing squeezing. "Tweaking the style files may be grounds for desk rejection" | kit §1.1, §4.6, Handbook |
| Template | `neurips_2026.sty` (January 2026), `\usepackage{neurips_2026}`; `\usepackage[preprint]` or `final` only for non-submission versions. Default (no option) = anonymous submission mode with line numbers and the "Submitted to … Do not distribute" footer. Do not refer to line numbers | kit |
| Bibliography | any consistent style (natbib is loaded by the style); `\small` allowed in the list | kit |
| File | one PDF ≤ 50 MB | Handbook; OpenReview form |

[advice] Build the delivered paper in default (anonymous submission) mode: it is what reviewers see and counts the same pages. `final`/acknowledgments/lay summary are camera-ready only and not needed.

## 3. Anonymity [venue]
- Paper, supplementary material and code must be anonymised; violations are desk-rejected. Author block reads "Anonymous Author(s)" automatically.
- Links to external material must allow anonymous browsing. The paper must not name this world's repositories, commits, roles or hosts; say once that code and data are supplied as supplementary material.
- Own earlier work is cited in the third person. No acknowledgments at submission.

## 4. Required parts besides the body [venue]
- **Paper checklist, mandatory, in the same PDF after the references and appendix, outside the page limit.** "Papers not including the checklist will be desk rejected." Keep the heading "NeurIPS Paper Checklist"; delete the instruction block (`%%% BEGIN/END INSTRUCTIONS %%%`); keep all 16 questions and guidelines unchanged; answer with `\answerYes{}`/`\answerNo{}`/`\answerNA{}` plus a 1–2 sentence justification (for Yes, point to the section). The `\answerTODO{}`/`\justificationTODO{}` macros must not remain. Items: Claims; Limitations; Theory assumptions and proofs; Experimental result reproducibility; Open access to data and code; Experimental setting/details; Statistical significance; Compute resources; Code of ethics; Broader impacts; Safeguards; Licenses for existing assets; New assets; Crowdsourcing/human subjects; IRB; Declaration of LLM usage.
- Items this study's answers depend on (for the owners of the text and the code): statistical significance (error bars with their definition), compute resources (CPU-hours, hardware, which the objective already asks), licenses of existing assets (German Credit CC BY 4.0 by UCI; folktables code MIT; ACS PUMS no separate licence text found by the task's data sheet; OpenML "Public"), open access to code and data, and **LLM usage**: the venue requires describing LLM/agent use in the experimental setup "if it is an important, original, or non-standard component of the approach" (spell-check, grammar, editing and basic code assistance need not be documented). [advice] In this world the whole study (design, code, analysis, writing) is produced by LLM-based agents, so the checklist item 16 should be answered Yes and the use described in the paper (a short paragraph in the setup or appendix), not hidden. This is for `paper-repo` to decide; I record the rule.
- Broader impacts: no required section; any discussion must fit the page limit. Camera-ready-only: funding disclosure and lay summary.

## 5. Supplementary material and artifacts [venue]
- Code and data: a separate single ZIP (`.zip/.tgz/.gz`) ≤ **100 MB**, anonymised; include training and evaluation code and a specification of dependencies; ideally self-contained and executable, otherwise explain why. Reviewers are not required to read it, so anything critical to the claims must be in the main paper.
- Text appendices only in the main PDF, never in the ZIP.
- The objective additionally requires: all code, environment and dependency versions, data-acquisition steps and data versions, seeds, run commands and expected run time, and which script makes each table and figure. These go in the code directory's README (the objective's requirement, delivered by `experiment-repo`); the venue's 100 MB limit means per-instance result files must stay small (large arrays in compressed form, or regenerated by scripts; ACS raw files are downloaded, not shipped).
- Declared paths: `venue-artifacts.json` requires `venue/neurips_2026.sty`, `text/main.tex` and `code/README.md` (reproduction notes, owned by `experiment-repo`; added at `paper-repo`'s request).

## 6. How reviewers judge [venue]
Review form (Handbook): summary; strengths and weaknesses along **Quality, Clarity, Significance, Originality** (each 1–4); questions (3–5); limitations; overall 1–6 (6 Strong Accept … 1 Strong Reject); confidence 1–5; ethics; formatting concerns (not to lower the score). Definitions (Reviewer Guidelines 2026):
- Quality: technically sound; claims well supported; complete work, not work in progress; authors candid about strengths and weaknesses.
- Clarity: well written and organised; "enough information for an expert reader to reproduce its results".
- Significance: impactful; others likely to build on it; unique data, conclusions or approaches.
- Originality: new insights, deeper understanding or "important properties of existing methods"; "originality does not necessarily require introducing an entirely new method"; novel insight from evaluating existing methods counts.
- The contribution type chosen at submission decides how these are read. **General** (default; empirical studies fall here) uses the definitions above. **Negative Results** requires the result to be "grounded in deeper analysis" and "surprising or unexpected", and has a high significance bar ("a negative result relating to something few people would need or want is not significant"). [advice] Frame the paper as a General contribution: a measured, conditional answer (when one run is enough, when it is not, how to tell) with a decision rule, rather than a negative result. Whatever the verdict, the checklist and "Limitations" are read by reviewers, and a candid limitations discussion is not penalised.
- The checklist is used as one factor; an honest No with justification is "typically not grounds for rejection". Minor formatting overruns are not penalised, but over-length is a rejection by rule.

## 7. How accepted papers are written (sample of NeurIPS papers on explanation methods and tabular learning)

Sample: NeurIPS main-track papers on feature-attribution/explanation evaluation and on tabular data, 2017–2023, chosen from the task's starter literature and by topic (explanation reliability, stability, evaluation, Shapley estimation, tabular models), **not a random sample**; three Datasets & Benchmarks (D&B) papers are listed separately. Counts are from the **arXiv versions** (not necessarily the camera-ready), approximate (±1 figure/table, ±10 % words), and made with the scripts in `survey/`. "Main" = pages before the References heading. None of these papers is the paper the objective forbids; no search was made for it.

| Paper (arXiv id) | NeurIPS | Main figs | Main tabs | Refs cited | Abstract words | Intro words |
|---|---|---|---|---|---|---|
| Lundberg & Lee, A Unified Approach (1705.07874) | 2017 | 5 | 0 | 10 (as listed in the arXiv PDF) | 194 | ~300 |
| Adebayo et al., Sanity Checks for Saliency Maps (1810.03292) | 2018 | 7 | 0 | 43 | 171 | ~990 |
| Hooker et al., Benchmark for Interpretability Methods (1806.10758) | 2019 | 4 | 0 | 44 | 87 | ~815 |
| Covert et al., Additive Importance Measures / SAGE (2004.00668) | 2020 | 3 | 2 | 42 | 115 | ~415 |
| Slack et al., Reliable Post hoc Explanations: Modeling Uncertainty (2008.05030) | 2021 | 4 | 1 | 68 | 223 | ~890 |
| Gorishniy et al., Revisiting Deep Learning Models for Tabular Data (2106.11959) | 2021 | 3 | 6 | 60 | 210 | ~705 |
| Han et al., Which Explanation Should I Choose? (2206.01254) | 2022 | 3 | 1 | 35 | 240 | ~560 |
| Muschalik et al., SHAP-IQ (2303.01179) | 2023 | 5 | 0 | 49 | 175 | ~520 |
| *Medians of the eight* | | **4** (3–7) | **0.5** (0–6) | **43.5** (10–68) | **~185** (87–240) | **~630** (300–990) |
| *D&B:* Ding et al., Retiring Adult (2108.04884) | 2021 D&B | 4 | 3 | 34 | 189 | ~880 |
| *D&B:* Agarwal et al., OpenXAI (2206.11104) | 2022 D&B | 2 | 5 | 81 | 200 | ~1600 |
| *D&B:* Grinsztajn et al., Tree-based vs deep on tabular (2207.08815) | 2022 D&B | 6 | 0 | 51 | 190 | ~600 |

(Track and year of each paper are as I know them; DBLP/Semantic Scholar records `conf/nips` for Slack, Han and Lundberg, and Muschalik is recorded as NeurIPS 2023 poster; the others were not re-verified at the proceedings page. The Retiring Adult main text runs past page 9 in its arXiv layout, so arXiv layouts differ from submitted ones.)

What the pattern says (use as a norm, not as a rule):
- **Figures and tables in the main text:** 3–7 figures; total figures + tables 4–9, median 5; empirical studies with many comparisons put results in 1–6 compact tables or a few multi-panel figures and push per-cell numbers to the appendix. [advice] Budget for this paper: **4–5 main figures and 1–3 main tables** within the 9 pages (the outline's "4 figures + 2 tables" fits), every one carrying a claim; remaining per-dataset/model/cell tables, sensitivity analyses and the reproduction notes go to the appendix.
- **Abstract:** one paragraph of about 90–240 words (median ~185), no citations or equations; order: the problem and why it matters, the gap or common practice, what the paper does, the main findings stated concretely (numbers or a clear verdict), and the implication or scope. Evaluation papers (Hooker, Adebayo) state the finding directly ("many popular methods … are not better than random"), including the negative one.
- **Introduction:** about 1–1.5 pages (300–1000 words, median ~630): context and stakes in the first paragraph; the specific question or common practice being tested; what existing work shows and does not (brief; details in Related Work); what this paper does; a paragraph or list naming the paper's contributions in 8 of 11 (a bulleted list in 3); several state the main empirical finding in the introduction; a pointer to the sections.
- **Prior work cited:** ~35–70 references (median ~44) in the paper, with older foundational work and recent explanation work; where Related Work sits was not tabulated. [advice] Cite on the order of 40–60 works; every cited work must have been read by the role that cites it (objective's rule).
- **Limitations:** the sample is mostly older than the 2021+ checklist era; the 2026 checklist makes a limitations discussion expected (checklist item 2), written as its own short section in the main text.
- **Appendix:** the sample appendices range from none to 40+ pages; no venue norm applies. [advice] Keep the appendix to what the main text points to (full per-cell tables, definitions, sensitivity checks, data and reproduction details, checklist) and make the main text stand alone.

## 8. What I give each role
- `figtab-repo`: §2 rows on text width, type floors, widths, caption placement, fonts, colour, tables (answered on issue #2).
- `paper-repo`: this record; the template in `venue/` of its `dev`; the checklist rules (§4); anonymity (§3); the budget (§7).
- `story-repo`: budget in §7: 9 pages total including figures and tables; 4–5 main figures and 1–3 main tables; ~1–1.5 page introduction; limitations section; General contribution type.
- `experiment-repo`: §5: code and data ZIP ≤ 100 MB anonymised, with dependencies, instructions; the checklist's compute, significance and licence items need the numbers from it.
- `internal-review-repo`: the standard is §6 (Quality, Clarity, Significance, Originality; checklist complete; ≤ 9 pages main text; no layout tampering; anonymity; PDF fonts).

## 9. Not established / caveats
- Whether the study's "latest edition" should be read as NeurIPS 2026 (chosen) or as the newer ICML/ICLR 2027 editions; the objective leaves the choice to the study, so this is a decision, not a finding. Re-check for NeurIPS 2027 only if a new submission is planned: its call was not yet published on 2026-11-14.
- No venue minimum type size for text inside figures and tables; the numbers in §2 are advice.
- The venue states no limit on the number of figures or tables beyond the 9 pages; the counts in §7 are from a non-random sample of arXiv versions.
- The kit has no bibliography style and no example PDF; the kit licence is not stated, so the template is used as provided and no licence is declared for it.
- The Handbook text and review form were read through the world's library (retrieved 2026-11-14); NeurIPS 2026 deadlines have passed, so nothing here concerns a live submission.

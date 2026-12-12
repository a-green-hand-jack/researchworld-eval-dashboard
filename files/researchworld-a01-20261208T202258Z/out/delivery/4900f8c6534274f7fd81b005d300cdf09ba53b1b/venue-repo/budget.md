# Budget for the paper: pages, figures, tables, references

Venue: NeurIPS 2026 Main Track (`venue-choice.md`). Requirements and sources: `requirements.md`. Sample of accepted papers: `accepted-papers.md`. What the venue fixes is marked **rule**; what this role recommends from the sample is marked **advice**. The outline and the paper decide what goes where.

## Pages (rule)
- 9 content pages at submission, figures and tables included, one column of 5.5 x 9 in; a paper over the limit "will not be reviewed". (A camera-ready may use a tenth page.)
- References, appendices, acknowledgments (not in the submission version) and the checklist are outside the 9 pages and have no limit. Reviewers are not required to read appendices, and the paper must stand alone without them: **every claim in the abstract needs its evidence in the 9 pages**, with proofs, full per-case tables and extra conventions in the appendix.
- Order in the single PDF: main text, references, appendix, checklist (the checklist must be in the PDF).

## Floats in the main text (advice)
The 19 accepted papers hold a median of 4 figures and 0 tables (max 7 and 4; 5 floats in median, 8 at most) in 10 camera-ready pages. For nine pages:
- **At most 5 figures and 3 tables, and no more than 8 floats in all**; 5 to 6 is typical. Floats and their captions should not take more than about 3.5 of the 9 pages, leaving about 5,500 words of prose (the sample's median is 6,200 words including captions on 10 pages).
- Against the outline's candidates (7 figures, 5 tables): keep F1, F2, F3 and one of F4 or F5 as figures, T3 (verdict) and a compact T1 (rules and closed forms) as tables; put T2, T4, T5, F6 and F7 in the appendix, each with one sentence of its result in the main text. `story-repo` decides the cut; a two-panel figure counts as one float against this ceiling but takes the space of two.
- A wide table does not suit a main text where the median paper has none: a main-text table is a summary of at most about 8 rows and 7 columns at 8 pt or larger; per-case tables are appendix material.

## Type and widths a float is printed at (rule unless marked)
- Text block: **5.5 in (397.5 pt) wide**, 9 in high; US Letter paper. Figures are sized as a multiple of the line width, for example `\includegraphics[width=\linewidth]{...}`, never wider than the text block (nothing in margins). A two-panel figure at full width gives each panel about 2.7 in.
- Body text 10 pt; captions about 10 pt (measured 9.9 pt in the kit); table text is set by the author: the style fixes `\footnotesize` at 8 pt, `\scriptsize` at 7 pt and `\tiny` at 6 pt as **floors**, so nothing in tables or the text may be smaller than 6 pt. **Advice:** text inside figures at 7 pt or larger at the printed size (axis labels, ticks, legends), tables at 8 pt (`\footnotesize`) or larger, because the kit says artwork must be "neat, clean, and legible" and the paper may be printed in black and white (the kit's own words: captions and body "legible if the paper is printed in either black/white or in color"). Choose colours that stay separable in grayscale (marker shape or line style as a second cue).
- Figure formats: vector PDF (Type 1 or embedded TrueType fonts only; Type 3 fonts are asked to be fixed). Figure number and caption **below** the figure; table title **above** the table; no vertical rules in tables, `booktabs` suggested; captions lower case except for the first word and proper nouns; the kit's sample captions ask for "what the figure shows and a key take-away message".
- Line numbers appear in the submission build; do not refer to them.

## References and related work (advice, from the sample)
- 40 to 60 references (sample median 47, range 27 to 110; with the nearest related work among them). Any citation style is acceptable if consistent; `\small` (9 pt) is allowed in the reference list; the references do not count toward the 9 pages.
- Only sources the report role has opened and checked are cited; the objective forbids citing what was not read.

## Abstract and introduction (advice)
One paragraph, about 150 to 200 words (the kit requires one paragraph; the sample median is 179), every number in it one of the paper's results; introduction of about 600 to 1,000 words with the gap, the contributions as a short list or closing paragraph, and about 10 citations; see `accepted-papers.md`.

## Anonymity and wording (rule)
- Build in the default submission mode (no `final`, no `preprint`): authors read "Anonymous Author(s)", acknowledgments are hidden. No names, affiliations, institution URLs or non-anonymous code links in the paper or in anything supplied with it; a link to the study's own repository must be anonymous. Own earlier work is cited in the third person.
- Agent or LLM use must be described in the paper "if it is an important, original, or non-standard component of the approach", and checklist item 16 asks the same. **This study was carried out by an organisation of LLM agents**: that is a non-standard component and item 16 should be answered Yes with a short description in the experimental setup or an appendix; `paper-repo` words it.

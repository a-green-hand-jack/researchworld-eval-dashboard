# Review of paper-repo#8 (main -> release), head built-from 2ea7a458094197708be2d05d6a44d98143cd67a8

Read: `main/document.pdf` of the `document` branch (22 pages; main text pp. 1-9, NeurIPS 2026 template, no Type 3 fonts), then the sources, `results/` and logs behind it.

## What the paper claims and whether it holds
Regression (Chin-style) GATE estimators extrapolate: variance = leverage of the endpoint contrast (closed forms (1), (2)); bias = exact projection error; the feature map decides variance vs bias; no diagnostic computed from the data beats mean degree and p; a curvature-bound rule is valid but licenses almost nothing.
Checked against the delivered results/logs: 4868 cells, median |bias-th| 0.0043, corr 0.997, |z|>3 in 2.5% (analysis_core.log); winner counts 46/37/17/14/12 = 126 and 36/20/19/... flat baseline (summary_c3_winner_counts.csv); rule shares 1.8%, 7.5% recall, 77% beyond tolerance (summary_c5_kernel_followup.csv); proof of (1) and Proposition B re-derived by hand. Numbers trace; the analysis side is careful, with MC SEs, held-out AUCs, controls, public graphs, and honest negative/limit statements. No fabricated or untraceable number found.

## Findings
must
1. Citations render with the author twice ("Eichhorn et al. Eichhorn et al. [2024]", "Aronow and Samii Aronow and Samii [2017]", "Eckles et al. Eckles et al. [2017]", "Chin Chin [2019]" ...) in related work and intro: `\cite` is textual under plainnat while the name is also typed. Use `\citet` without the typed name, or `\citep`. Visible on p. 1-3.
2. Reading burden of the abstract and Section 4. The last third of the abstract ("a rule given a curvature bound is valid but, even in its exact form, licenses almost no curved mechanism and is blind where slopes or baselines vary by unit"; "model disagreement for the count map excepted") cannot be followed by a reader outside the study: say what the rule is and what "licenses" means in one plain sentence, and state the headline result in words. Sections 4.2-4.6 are paragraphs carrying 30-60 numbers each (pp. 6-9), with one table and one figure for the whole of 4.3-4.6; the venue's accepted papers carry the evidence in a plot or small table. Move the supporting counts to the appendix and let each subsection state its one claim, the number that carries it, and point to the figure/table (Fig. 3 / Fig. 4 / Table 1 already exist). The paper reads as a record of the study there.
3. Fig. 2 (bottom C) against its caption and text. The caption says "mech.×d* is an in-sample lookup that favours the label", the figure has no such bar (it shows `mech.`, the in-sample mean, 0.73), and Sec. 4.2 quotes 0.91 for the lookup of the mechanism label by degree, which results/summary_h2_summaries.csv gives as leave-one-graph-out, not in-sample. The figure must show the number the text compares against, labelled as computed, and the caption must say which it is.
4. Appendices F and G: their headings stand on p. 13 followed directly by "NeurIPS Paper Checklist"; Tables 3-5 (the control, public-graph sweep and coverage the main text cites as "Table 3/4/5") are placed after the checklist (pp. 16+). Put the floats in their appendix sections (e.g. `\FloatBarrier`/`[H]`), so the checklist is last.

may
- 29 references against a sample median of about 40: related work on regression adjustment/exposure models under interference and on bias of misspecified OLS (White-style projection, sandwich theory) is thin; the "exact projection" and "leverage" results are classical OLS facts, say so and cite, and keep the claim of novelty to the application.
- The baseline of Han and Ugander's covariate selection was not run (disclosed); a reviewer will ask. A small run, or one line saying why it cannot change the conclusions, would help.
- "Sections 4.1-4.3 were fixed before they were run": say where this is recorded (the results README labels the tiers), or soften.
- Figure 4 panel B title overlaps the legend; Fig. 5 x tick labels collide ("0.4 0.8 0 0.4 0.8").
- Table 1 mixes a rule with benchmark rows given the true B; consider moving the benchmark rows to the appendix table and keeping one headline contrast in the main text.

## Strongest objections a venue reviewer would raise, and the answer
- Novelty/contribution thin and mostly classical OLS theory: answered by the closed forms, the exact bias for misspecified smooth models checked on 4868 cells, and the extrapolation framing; the positioning against Chin and Eichhorn et al. is explicit. Partly open (may 1).
- Simulated only, shapes chosen by the authors: stated as the first limitation; two public graphs; scope written.
- Main claim (variance law, projection) tested on the data it concerns: yes, with control cells where the model is right, and where the law is a floor (degree baselines, shared neighbours) reported with the distance-two decomposition.
- Baselines: DM, Hajek (undefined at the degrees used, stated), learners, oracle regression; Han-Ugander not run (disclosed).
- Certainty of numbers: MC SEs, block-bootstrap intervals over cells; exploratory vs confirmatory tiers separated.
- Readability: must 2.

## Conclusion
Request changes on the version: must 1-4 are fixable by the report and presentation roles without new computation. After they are fixed and `release` is offered at the new head, the version is supported as a paper on the evidence so far (the research itself holds).

## Re-review at c54cbd0 (document built from c54cbd0)

Resolved: finding 2 (counts moved to the appendix; abstract and §4 now carry one claim each, readable), finding 3 (Fig. 2 bottom C shows the leave-one-graph-out bar, caption and text agree), finding 4 (Tables 4–6 now precede the checklist; headings and tables are together). Main text is still 9 pages; the Han–Ugander omission and the classical OLS basis are now stated (White, Buja).

Open, must (one line to fix): finding 1 is not complete. Related work, p. 3, still prints two author names twice: "Sävje et al. [Sävje et al., 2021]" and "Chen et al. [Chen et al., 2023]" (`related.tex` line 5: `S\"avje et al.~\citep{savje2021average}` and `Chen et al.~\citep{covdesign2023}`; use `\citet`). 

Nothing else holds the version. I will approve the head that fixes this.

## Approval at 54d2a8a

The only change since c54cbd0 is `related.tex` line 5; the built document (built-from 54d2a8a) now reads "Sävje et al. [2021]" and "Chen et al. [2023]". 25 pages, main text 9, no Type 3 fonts. No must finding remains; the may findings (reference count, Han–Ugander not run, "fixed before run" pointer) are left to the report role for the final version.

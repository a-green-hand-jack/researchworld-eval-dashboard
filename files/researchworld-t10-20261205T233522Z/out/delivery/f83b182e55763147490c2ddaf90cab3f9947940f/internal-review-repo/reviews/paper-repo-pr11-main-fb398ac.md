# Review of paper-repo#11 (main -> release), document built from fb398acb9b7f23ae9381da41fabdbe09efb2f504

Read: `main/document.pdf` of the `document` branch (27 pp; `built-from` = fb398ac = head of `main`), then the sources, `results/`, `code/`.
Conclusion: **request changes** (2 `must`, both small; the research content is supported).

## What I checked

### Numbers (recomputed from the delivered result files with my own scripts; `paper | file | recomputed`)
| paper | source | recomputed | |
|---|---|---|---|
| `make_numbers.py results -> numbers.tex` (373 macros) | results/*.csv | regenerates identically | ok |
| max Vr/σ² 0.0256 [0.0227,0.0284], R=0.9875 (gene_expression, spline7) | e2_audit.csv | 0.025564 [0.02268,0.02842], R 0.98746 | ok |
| other pools ≤0.0069; hgb max 0.0233 (≤0.0098 other pools) | e2_audit.csv | census_income 0.0069, hgb gene 0.02334, census_income hgb 0.0098 | ok |
| 28 headline learner-dataset points, 23 valid for method and PPI++ | e3_verdict_c2b.csv; cross-checked against e3_cell_summary.csv (28/28 rows identical in ratio, coverage, valid) | 28, 23 | ok |
| ratios 0.989–1.013; none ≤0.95; 6 below 1, 4 of them >1 vs unclipped; vs unclipped min 0.9955 | same | 0.9891–1.0128; 0; 6; 4; 0.99550 | ok |
| 60 predictors, 11 valid (spline, non-control), r(log) 0.97 [0.91,0.99]; median abs err 3.8% / 1.8%; ratios 0.809–0.891; 11% over unclipped (0.894) | e4_spectrum.csv, e4_verdict.csv | 11; 0.9685 [0.908,0.989]; 0.0382 / 0.0180; 0.809–0.891; 0.894 | ok |
| E5: 63 confirmatory all within factor 2, median 1.10, range 0.56–1.73; 97 descriptive: 30 in band, 6 censored, 61 outside | e5_nstar.csv | 63/63, 1.104, 0.557–1.727; 30/6/61 | ok |
| E1: 763 cells with nonzero prediction, 1 outside 99.9% (|z|=3.43), 196 cells, 100,000 reps | e1_gap.csv | 763, 1, 3.433, 196, 100000 | ok |
| 325 judged (cell, learner) rows, measured ≥ closed form, max excess 0.053 at n≥300 | e3_formula_vs_data.csv | 325, 0 negative, 0.0529 | ok |
| Table 3: n≤100, 50 cells; shipped PPI++ valid 1 (normal), 10 (t); unclipped 0; labeled-only 17/25; pooled 11–13; median coverage 93.2% | e3_cell_summary.csv | 50; 1; 10; 0; 17/25; 12–13 (spline 12, quad 13); 0.9318 | ok |

### Headline recomputed from raw data (own script, `ppi-python` 0.2.3 data, gene_expression)
Out-of-fold affine vs cubic-spline MSE gives ρ̂ = 0.0262 (paper 0.0256 with its fold seed and 7 knots), R = 0.9872. At (n,N) = (1000, 10000), 400 repetitions, `ppi_py.ppi_mean_ci` (shipped PPI++) against my cross-fitted pooled spline estimator: mean paired width ratio 0.9924 (paper: 0.9915 at 10,000 repetitions); coverage 0.9725 / 0.9675 (400 reps, SE ≈ 0.009; paper 0.9625 pooled). Consistent.

### Theory
Re-derived Proposition 1 (PPI++ variance σ²/n + Vr/n + β²Vf/(n+N); pooled σ²/n + (Vr+β²Vf)/(n+N); excess VrN/(n(n+N))), Eq. (2) and Eq. (3) algebra (the clip term (rβ−(1+r))²/(r(1+r))·Vf/σ² is exact). All correct. `code/src/estimators.py` `lam_ppipp` equals the paper's λ̂ (the factor 2 cancels), `family` the variance of Eq. (6).

### Claims, process statements
Abstract and the five contributions each trace to a row above. Post hoc labels (unclipped PPI++, C3 conditional analyses, capacity-sweep reading) are in the text and Appendix F, and match `results/` provenance. The exclusion-rule encounters are recorded (Appendix F, README). No undefined reference or `??` in the built PDF; fonts are embedded; main text ends on p. 9; checklist present.

## Strongest objections a NeurIPS referee would raise, and the answer in the version
1. *Novelty*: the bound and the efficient estimator are classical. The paper says so and claims the exact PPI++ gap, the implementation clip term, the audit and the null; a Theory/Negative-result paper at the venue's bar. Weakest point: the gap is a short algebraic identity. Answer: stated honestly; the audit and the finite-sample cost experiments carry the weight.
2. *The null rests on a lower end for ρ*. Answered by the 6-learner audit, bootstrap intervals, and a 34-row capacity sweep, with the text calling it a lower end, not a bound.
3. *Where gains exist, the evidence is thin*: 11 valid predictors, 4 of them (ACS, n=1000) carry the gain, one (gbm→exp) the 19%; most of that 19% is the clip (11% over unclipped). The paper discloses all of it (two clusters, conditional on validity, post hoc r=0.95 at n≥300, r=−0.43 over all cells). Adequate for a `release`; see `may` 3.
4. *Validity at small n and the useless diagnostic*: reported as findings (Table 3, §5.7).
5. *Readability*: see `must` 1.

## Findings
**must 1 — Abstract (and the contribution list) cannot be followed on a first reading by a reader outside the study.** The abstract is about 250 words with 17 numbers and intervals; the venue record (`venue-repo/accepted_papers.md`) asks for 130–210 words in the order setting → gap in prior work → the proposal → the guarantee → one closing sentence on experiments, and no corpus abstract carries a numerical result. Terms are used undefined: "recalibrated interval" (the pooled cross-fitted estimator is never named in the abstract), "six headline cells", "shipped / unclipped PPI++", "constructed predictors", "the formula, with the cost of learning the regression, predicts the measured ratio where coverage is valid (11 predictors, median absolute error 1.8%)", "closed-form crossover in n is right within a factor 2 where its expansion applies", "lower end". Fix: rewrite in the venue's order with at most ~4 numbers (the 1.25% floor on the nine pools; the 19%/11% ceiling on constructed predictors at n=1000; validity at n≤100), defining recalibration in one clause and moving the rest to Section 5; contribution 3 of the introduction likewise (correlations, error medians and "−0.43" in one item). Owner: paper-repo.

**must 2 — The delivered reproduction map is stale and misnumbered.** `README.md` (paper item → script) lists "Fig. 4 (crossover)" `fig4_crossover.pdf`, "when E5 is delivered", and "Appendix figures: coverage map, C5". The built paper has Fig. 4 = capacity sweep (`figa_capacity.pdf`, `figa_capacity.py`—absent from the README), Fig. 5 = coverage map, Fig. 6 = C5 diagnostic, Fig. 7 = crossover (`fig4_crossover.pdf`). The task requires that each table and figure of the paper be traceable to its generating script. Fix: regenerate the table with the paper's numbers (Figs. 1–7, Tables 1–4), the file, the script and the result files, from the paper's `\includegraphics` list. Owner: paper-repo (figtab-repo supplies the script names).

**may 1** — Introduction contribution 2 and abstract: "so the floor is within 1.25% of PPI++" reads as a bound; the text of §5.2 correctly says "no learner we tried" / a lower end. Say "the floor we can estimate".
**may 2** — Fig. 3 is crowded (two learners, filled/hollow/triangles, fit statistics in the panel); a reader cannot see the 11 valid points that carry the claim among ~100 hollow ones. Consider showing the valid points only in the main text and moving the full scatter to the appendix.
**may 3** — The claim "the formula tracks the gain" in §5.5 would be better stated as: valid points form two clusters (4 at n=1000, 7 at n=100); one point gives the 19%. The text says it; the abstract does not.
**may 4** — The main text reads in places as a study record ("pre-set requirements", "pinned", repeated "post hoc" tags and pilots; "clipping f followed a pilot (Appendix F)" in the limitations without saying what clipping f is). Keep process details in Appendix F; one sentence of status in the text.
**may 5** — Section 5 is dense; fewer per-sentence numbers (counts of cells) would help; the numbers are available in tables/appendix.

## Not checked / limits of this review
I did not rerun the 10,000-repetition cell grid or E5; I rely on the delivered result files for them, checked for internal consistency (e.g. e3_cell_summary vs e3_verdict_c2b) and on the sample recomputation above. Per-repetition raw arrays are release assets I did not open.

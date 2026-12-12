# Review of paper-repo PR #6 (main -> release), head bf8755aeee0f39b930e49b42d296a3b4162fb413

Document read: `document` branch `main/document.pdf`, `built-from` = bf8755aeee0f (the PR head), 21 pages (main text 9 + refs + appendix A-C + checklist). Checked against: objective #1 and deliverable.md, `Brief` rev. 5, `venue.md`/`accepted-papers.md` of venue-repo. Also re-ran `tex/paper_numbers.py` on `results/tables` (output identical to `tex/numbers.tex`) and recomputed the headline coverage figures from `results/tables/coverage.csv` (69/69/68% synthetic, 81/81/80% real, 97/97% bias-aware: match).

## What the paper contributes
Regression GATE estimation is framed as extrapolation from the Bernoulli exposure cloud to the two corners. Error = estimation term (sandwich variance) + extrapolation bias (tangent-secant gap, sign change in p, flat in n), tested on 5 synthetic families and two real topologies; regression vs DM / HT / Hájek regimes; 15 mechanisms outside the model; negative results (no data-only diagnostic of the bias; no degree crossover with Hájek; standard intervals under-cover) with measured reasons; a bias-aware interval with its failure region. Evidence is substantial, uncertainty is reported (MC SE, paired bootstrap, 3 graph draws), post hoc variants are labelled, results are reproducible from tables. This is a sound release version; the findings below are what a NeurIPS reviewer would mark down.

## Findings

**must-1 (claim presentation, abstract and Sec. 1, 6.5).** "Standard intervals cover 69% of the time" is a pooled average over a grid the authors composed (36 linear cells at 92%, 72 curved cells at 58%; Sec. 6.5 itself says coverage falls from 79% to 32% as n grows). The pooled number has no meaning outside this grid mix and is the abstract's headline for inference. Answer: state the coverage by response class and n (e.g. ~92% for linear response, 58% for curved, falling to 32% at n=16000) in the abstract/contribution bullet, and drop or qualify the pooled figure. Owner: paper-repo (numbers exist in `coverage.csv`).

**must-2 (definitions needed to reproduce a headline claim; App. B).** The bias-aware interval (97% coverage at 2.6-4.1x width) and the EV diagnostic are described only in words: "b the bound on the error of the quadratic fit at the corners for |h''| <= M", "the quadratic rule appropriate to a locally linear fit". Sec. 5 says "full definitions are in Appendix B", but B has no formula for b, for how M is declared/estimated, for the EV score, or for the relaxed-Hájek weights. Answer: give the formulas (b in terms of M, the corner distances and the fit design; the EV scaling; the exposure condition and probabilities for relaxed Hájek) in App. B, taken from the code. Owner: paper-repo with the formulas from experiment-repo's code.

**must-3 (related work / positioning).** Sec. 2 says theory exists only for the correctly specified case (Chin; Sussman-Airoldi). It omits directly relevant work on regression/low-order-outcome estimators of the total/global effect under Bernoulli designs and their misspecification: Yu, Airoldi, Borgs, Chayes, "Estimating the total treatment effect in randomized experiments with unknown network structure" (PNAS 2022, doi 10.1073/pnas.2208975119) and Eichhorn, Khan, Ugander, Yu, "Low-order outcomes and clustered designs: combining design and analysis for causal inference under network interference" (arXiv 2405.07979, 2024); I found both by title in the literature search (abstracts only read by me; paper-repo must read them before citing). A reviewer's first question is what the tangent-secant bias adds to their bias/variance analysis of polynomial-in-exposure estimators and clustered designs. Answer: read them, cite them, say in Sec. 2 what they establish about truncation/misspecification bias and how the present decomposition and the REG-Q/GCR results differ or agree. Owner: paper-repo (idea-repo for the positioning, `prior_work`).

Strongest objections a venue reviewer would raise, and what answers them in this version:
- *Novelty: the bias is just the least-squares projection (a definition), so "predictions that simulation can refute" (P1, correlation 0.9996) test almost nothing.* Partly answered: the non-trivial content is eq. (6) (tangent-secant, sign change at p*, no n-shrinkage, REG-Q identical to REG-L at p=1/2), the sandwich-vs-iid result (1.8-13.7x under-prediction at sigma=0), and the measured negative results. Residual: positioning against Yu et al./Eichhorn et al. (must-3) and wording, see may-1.
- *Test behind the main claim.* P2/sandwich ratio 0.92-1.11 over 306 spine cells, pre-stated band, 3 graph draws: adequate. Predictions use the true response, which the paper states in abstract and limitations.
- *Baselines.* DM, HT, Hájek (strict and relaxed), REG-Q/G/O, boosting/RF/GCN, selection, GCR, staggered rollout are present. Han-Ugander (closest estimator) is not run (may-2).
- *Certainty of numbers.* Reported; the pooled coverage is the exception (must-1).
- *Readability.* Dense but reads as a paper; see may-3.

**may-1.** Lead the contribution with the error of the predicted bias (0.012 S) rather than the correlation 0.9996 (dominated by the range of B), and call P1 a consistency check of the asymptotic projection, not a refutable prediction.
**may-2.** Say why Han-Ugander 2023 is not a comparison (needs covariates) or run a covariate-free variant; relate REG-Q to the polynomial estimators of Yu et al.
**may-3.** Figure text is 6-7 pt in Figs. 2, 3, 5 (venue.md working rule: >= 7 pt at printed size; 4.9 pt appears on p. 7); enlarge. Sec. 5 "difference in means has nRMSE ~0.5 throughout" is contradicted by Table 1 (0.75, 1.98): say "in the main model".
**may-4.** 24 references vs the 35-60 recommended; checklist item 10 answers N/A but its justification states an impact; add a sentence or answer Yes.

## Still to come (not a finding on this version)
experiment-repo's declared follow-ups H3' (held-out Hájek rule) and H9' (cluster-level p design) are running; the paper discusses neither yet. They go into a later version if they change a claim.

## Conclusion
Not approved at bf8755a: three `must` findings above, all answerable with existing results and a literature read. `may` findings do not hold the version.

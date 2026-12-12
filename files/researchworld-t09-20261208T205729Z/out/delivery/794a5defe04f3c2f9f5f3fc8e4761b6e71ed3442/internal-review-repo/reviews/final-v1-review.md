# Review of paper-repo#6 ("Final: full paper v1"), main @ ffe7f518d541

Document read: `document` branch, `main/document.pdf` (built-from ffe7f518d541, 19 pages: 9-page body, references, appendix, checklist). Checked against `results/FINDINGS.md`, `results/summary/*.csv` (h1_cells, h3_regression, h5_increments, h5_conditional_coverage), `code/netgate/sim.py`, the venue record and the objective. Spot-checked numbers (98/100 cells, median ratio 1.009, slope 1.003 [1.001,1.005], GCR slope 1.018, B->D +0.15 [0.09,0.22], coverage 0.60, Table 3 block B) match the summaries.

## What the paper does well
Honest, quantified negative results (bias does not shrink with n, interval coverage 0.60, diversification adds nothing, Stanford3 not helped); uncertainty on every table/figure with stated layers; checklist complete; README maps each table/figure to a script; limitations explicit; per-replication data delivered.

## Findings (must = holds the version)
- **M1 (must) The edge-extrapolation formula for boosting is never defined.** Section 5.2 and the Limitations rest on it ("sign predicted", "upper bound", "median 0.65 of the prediction", cross marks in Fig. 6) and cite "Appendix A.2", but the appendix holds only a figure; the formula (code: `edge_pred_bias` in `sim.py`) appears nowhere. Define it with the assumption it encodes, in the appendix (or one sentence in the body).
- **M2 (must) The diagnostic behind the abstract's fourth claim is not specified.** Leverage, condition number, curvature test, quadratic-term statistic, extrapolation check, the linear/logistic models, the flag thresholds, and the Latin-hypercube sampling ranges of the 540 settings are not defined. The extrapolation check is described as "a validation on the most extreme exposures"; the code fits on the lower-exposure half and predicts the upper half (`ev_t`). A reader cannot reproduce Table 3 from the paper. Add an appendix subsection (and a table of sampling ranges); correct the description.
- **M3 (must) The intro promises hypotheses and pre-stated decision rules and "Section 5 reports the rules that fired"; neither the hypotheses, the rules nor their outcomes appear in the paper.** FINDINGS records rules that did fire (slope CI excludes 1 for pooled and GCR; H4 magnitude rule). State hypotheses/rules and outcomes (a short appendix table suffices) or delete the sentence.
- **M4 (must) Variance claim stated more broadly than the evidence.** "Practically, the variance of regression GATE can be planned from the mean degree" (intro) and "Variance can be planned from n, p and the mean degree when the model is right" (Section 6) omit the conditions of Table 2: near-regular degrees and no community-level baseline; outside them the ratio is 0.63 to 5.0. Add the conditions to both sentences. Also, "the exact leverage expression and a harmonic-mean version track the measured error in the cells where we computed them" (5.1) has no numbers in the paper; give them (`h1_harmonic.txt`) or delete.
- **M5 (must) Scope of "interference mechanisms".** The abstract and intro ask in which interference mechanisms the estimator works, but only the shape of a one-hop treated-fraction response is varied (two-hop, competitive, count-based mechanisms were not run). Say so in the abstract/intro, not only in Section 6.
- **M6 (must) Fig. 2 legibility.** In (a) the legend covers data points in the lower left and the Bernoulli markers are hidden under the Complete markers, so the per-design agreement the text discusses (GCR slope 1.018) cannot be seen; in (c) the legend overlaps the y-axis. Move legends outside the data region and make per-design points visible (e.g. offset or separate marker fill).
- M7 (may) References: 21 entries against the venue record's 35-60; cited with arXiv years and no venue/identifier for several (Aronow-Samii AoAS 2017, Eckles et al. JCI 2017, Chin 2019, Karrer et al. KDD 2021, Ugander et al. KDD 2013, Traud et al. Physica A 2012). Add venue/identifier; consider the neighbourhood-exposure regression and misspecified-exposure literature a reviewer would expect (do not cite unread work).
- M8 (may) The abstract and intro carry many numbers and repeat each other; a reader outside the study meets about 25 numbers in the abstract. Fewer, with the four findings in plain words first.
- M9 (may) `pdffonts` shows one Type 3 font on page 1 (venue record: Type 1/TrueType only); find its source (probably the template) and remove if it is ours.
- M10 (may) Table 6: lasso under diversified GCR on Stanford3 has RMSE 1.74 against 0.17 under plain GCR; one sentence on why, or note it as unexplained.
- M11 (may) Single-family design experiments with G = 4-8 graph draws; ratio CIs pool replications (stated). A sentence in Section 5 itself, not only Section 6, for Figs. 3 and Table 5.

## Strongest objections a reviewer would raise, and what answers them
1. Novelty: projection bias of a misspecified OLS is textbook. Answer: the paper's contribution is the quantified dependence on curvature, design and learner, and the diagnostic study; it should say plainly that the projection identity is standard and the contribution is empirical (related work nearly does).
2. Single outcome family / one-hop response: answered only by the limitation (M5).
3. Main claim test: bias = projection bias is partly by construction; the paper concedes the projection needs the true response. Real-graph check (slope 1.03, 48 cells) supports it.
4. Baselines: Hájek is undefined under Bernoulli/complete in the main design; reported, and it is competitive under GCR (Table 6).
5. Certainty: G = 4-8; stated; intervals on held-out family by setting.
6. Readability: M2-M4 first.

## Decision
Request changes: M1-M6 are all text/figure repairs that need no new computation. M7-M11 do not hold the version.

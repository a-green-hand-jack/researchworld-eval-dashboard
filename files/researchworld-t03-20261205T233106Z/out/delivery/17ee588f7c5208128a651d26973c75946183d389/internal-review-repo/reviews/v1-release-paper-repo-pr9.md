# Review of Version 1 (paper-repo PR #9, main -> release), head 3e00d8e6a091

Document read: `document` branch, `main/document.pdf`, built-from 3e00d8e6a0917d8e4b9f105be92242be2db7ccea (28 pages, main text 9, then references, appendix, NeurIPS checklist). Checked against the delivered `results/*.csv`, `code/PREREG.md` and `code/README.md` at that commit.

## What the paper contributes
A measured, conditional answer to "when is one KernelSHAP run enough": three senses of reliability (reproducibility, accuracy, materiality), an instance-level criterion with bootstrap-interval verdicts, 21 dataset-model cells x two configurations of the shap KernelExplainer, exact references wherever the game can be solved, and three findings that are not obvious: (i) the shipped default enumerates for d <= 11, so its single run is exact there and the informative budgets lie below it; (ii) where it samples, the shipped selection step (l1_reg) biases values 2.4-3.0x the run-to-run noise, so the ranking can be adequate while the values are not; (iii) the background draw limits a single run as much as the sampler. Negative and unconfirmed results (H2, H4, H3 pooled against budget, borderline cells never extended) are reported.

## Checked against code and results (all consistent)
- Table 1 / Fig 2 / text 4.2: verdicts and adequate fractions at the default budget for the nine stochastic cells (cell_summary.csv); B90 values; 3-20% of default budget; "one grid step higher LR adequate in all three settings"; l1off >= 99% at m = 128/256/512 in every stochastic cell.
- 4.3: noise 0.05-0.23, bias 0.14-0.67, bias/noise 2.35-2.99 (paper: 2.4-3.0), l1off noise 0.00-0.03, bias <= 0.003; adequate fraction under rel-L2 0.10 0.000-0.225.
- Protocol R: 4 sufficient / 21 borderline / 7 depends of 32 attribute-level default cells; range 0.66-0.97.
- Background study (K = 10/100/500) German and GMSC values in bgstudy_summary.csv.
- H1-H5 outcomes against hypotheses.csv; PREREG changes are dated and say they were fixed before any repeat-run result was read; departures (R = 20, no extension of borderline cells, failed runs counted inadequate) are in Appendix C.
- Venue: NeurIPS 2026 style, 9 content pages, anonymous, checklist complete, no Type 3 fonts, reproduction notes (code/README.md) map every table and figure to a script and seed.

## Strongest objections a referee would raise, and what answers them
1. Novelty/significance: KernelSHAP noise and the l1_reg default are partly known. Answer: the paper frames its contribution as an empirical map plus the accuracy/reproducibility split, with a hedged related-work claim ("among the sources we found"); acceptable as a General empirical contribution, thin on references (see may-2).
2. The main claim rests on a study-chosen criterion (top-3 capture >= 0.95, 90% of 20 runs, 0.10 rel-L2). Answer: the paper says so each time, gives the tolerance curve (Table 4), five-variant robustness (Tables 2, 6) and shows the l1off verdicts robust and the default's not.
3. Baselines/comparisons: equal-cost alternative (two runs at B/2), global-ranking and random nulls, retrain-seed floor, background shift are all present.
4. Certainty of numbers: instance bootstrap intervals; variation over datasets, splits and training seeds is excluded and said so; German MLP reference is "converged, not exact" and validated on 155 + 3 instances; six stochastic non-additive cells only, so H1/H5 are labelled descriptive.
5. Protocol R target is a sampled 1000-row background (bias toward inadequacy); the paper reports the own-background split (Table 5) that isolates it.
6. Readability: very number-dense (see must-1, may-1).

## Findings
**must-1 (writing, Sec. 4.6, lines 277-281).** The main-text paragraph reports outcomes of "H1-H5" and their clauses ("H5 holds in its first clause and not in its tail clause", "H2 (error slope about -0.5, 10x spread...)") but defines them only in Appendix B. The paper has to stand alone without the appendix, and a reader cannot interpret these sentences. Answer: either state each hypothesis in a clause in 4.6 (one line each) or cut the paragraph to the hypotheses the main text actually uses (H1, H3, H5 are re-explained elsewhere) and leave the rest to Appendix B; page count must stay at 9.

**may-1 (readability).** Sections 4.2-4.5 and the intro bullets carry many ranges per sentence; Table 1 has 13 numeric columns and four verdict letters. Consider keeping in the main text only the numbers a claim needs, and moving the rest to the appendix tables that already exist (Table 7, 5, 4).

**may-2 (references).** 24 works against the venue record's norm of about 40-60 (median 44). A referee would expect at least Slack et al. 2021 (Reliable post hoc explanations: modeling uncertainty, KernelSHAP/LIME uncertainty), Covert et al. 2020 SAGE (in references.bib, apparently uncited) for estimator uncertainty/convergence, and further work on Shapley estimation error/permutation and paired sampling; every added reference must have been read.

**may-3 (intro claim).** The introduction states within-cell AUROC "0.77 against 0.54"; 0.77 is the observable, in-sample version and 0.68 against 0.57 the oracle one. Give both, or say "observable, in sample".

**may-4 (reproduction notes).** The task asks the notes to record any contact with the withheld source; the notes say nothing either way. One sentence stating none was encountered (if true) closes it.

## Conclusion
The work answers its question with evidence that matches the delivered results, the claims are scoped to the cells run, and negative results are reported. One `must` (undefined hypotheses in the main text) stands, small to fix. Changes requested; re-review after a push.

## Re-review at head a9c31a2 (document built from a9c31a21955a)

- must-1 closed: Sec. 4.6 now states each hypothesis in a clause (H1–H5) and reports its outcome; main text is still 9 pages, References from p. 10; the built PDF has no unresolved references or citations.
- may-1 (density): not changed; remains the owners' call.
- may-2 (references): Slack et al. 2021, Goldwasser–Hooker 2024 and Mayer–Wüthrich 2025 are now cited in related work, and adaptive stopping is named as a comparator not run. The reference list is still short of the venue norm; Covert et al. 2020 stays in the bibliography uncited. Not holding.
- may-3 (AUROC wording): the introduction now says "in sample". Closed.
- may-4 (withheld source): `code/README.md` now has a "Withheld material" statement. Closed.
- The edits since 3e00d8e are text and bibliography only (git diff: 7 files); no result or number changed, so the checks against the code and results in the first review still stand.

Decision: approved as Version 1 (release).

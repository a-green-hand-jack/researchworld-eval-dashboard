# Review of Version 1 (paper-repo#7, main -> release), head 4642b150fd36

Document read: `document` branch, `main/document.pdf` (`built-from` = 4642b150fd36e863141ba8e7586c7e70a46e10b3; 23 pages: 9 main, references, appendix A-B, checklist; no Type 3 fonts).
Checked against: experiment-repo release `data-v0.3` (`bootstrap_summary.csv`, `mechanism_items_saved_check.csv`, `mechanism_k2_org_bootstrap.csv`) and `src/bp/analyze_nested.py`.

## What the paper claims and whether the evidence holds
Corrected estimators (unbiased item-sample correction on a source-based prediction) keep their gain over the random-sample mean when the test model is stronger than all sources; prediction-only estimators (IRT, anchors) do not. Pre-stratified design on a frontier covariate matches random sampling with ~37% fewer items at n=100. Intervals near-nominal, ranking not improved, source-only diagnostic fails within benchmarks.

Verified from `data-v0.3`: every Table 1 row at n=100 (MAE, ratio, CI, verdict, minimal detectable ratio), the 37% [33,40] and 35% items saved, the per-benchmark range 27% (GPQA) - 52% (ARC) all match the files. The items-saved formula (n_eff/n = 1/(r^2(1-n/N)+n/N)) agrees with the interpolated check (1.61 vs 1.59). The paper's numbers are the files' numbers; no unsupported number found.

## Findings
must
- M1. Pre-specification is described two ways. Introduction (l. 40: "We fixed this distinction before looking at results") and Methods (l. 207: "before looking at any result") say the corrected/prediction-only split was fixed in advance; abstract (l. 8-10) and Sec. 6 (l. 232-234) say it was found in a first pass and the final analysis reproduces it without independent confirmation. State the actual history once, consistently, everywhere the split is introduced (the main claim rests on it).
- M2. Checklist item 8 says "Appendix A states the CPU-only machine and the run time of the full pipeline"; Appendix A states neither (nor does any section). The objective also requires environment, seeds, run commands and expected duration in the reproduction notes. Either give hardware and wall-clock time of the full pipeline (from experiment-repo's timing wrapper) in Appendix A, or correct the answer. Check the other 15 justifications the same way.
- M3 (final, not holding the release). `code/` is not yet in paper-repo although the paper says code is "released with the paper" and `code/README.md` gives the commands. Must be on `dev` and cited resolvably before `final`.

may
- m1. Abstract: "Their intervals ..." has no clear antecedent (the stratified design?); "beyond most sources" contradicts Sec. 3 ("at least as strong as every source"); "frontier covariate" is not defined for a first-time reader. At 215 words and ~12 numbers it exceeds the venue record's "at most three numbers, each with scope".
- m2. Items saved: the headline "about a third fewer items" assumes MAE ratio = SD ratio (analyze_nested.py l.177-179); the paper does not state it. One sentence plus the interpolation check (1.61 vs 1.59, already in `mechanism_items_saved_check.csv`) would answer a reviewer.
- m3. Introduction contribution bullet "predicts the error ratio within about 5%" omits that rho^2 is fitted on the test model's own items (in-sample; said only in Sec. 4/6).
- m4. Within-benchmark diagnostic: the paper reports -0.41 [-0.41, -0.27]; `mechanism_k2_org_bootstrap.csv` gives -0.405 [-0.406, -0.268]. Use the file's rounding (-0.40) and, since the point estimate sits at the interval's edge, report the paired top-minus-control difference (-0.31 [-0.31, -0.16]) or the reflected interval instead.
- m5. Sec. 6 "Margin and bias" is a ~25-line paragraph with ~40 numbers; split it, move the post hoc checks to the appendix and leave one sentence per finding. "Items saved -111%" is better said "needs 2.2x the items".
- m6. The family claim rests on three prediction-only estimators, two of which (anchors) never gain even on random hold-out; the abstract's "prediction-only estimators lose their gain" is carried by IRT alone. Say so in the abstract/intro (the text of Sec. 6 already does).
- m7. 31 references against the venue record's 45-70; several baselines named in Limitations (metabench-style selection, Pacchiardi et al., Zhang et al.'s own estimator) are not run - disclosed, so only a may.
- m8. Appendix A "the task excludes" / "the plan" speak of the study's process; word it for a reader outside the study.

## Strongest objections a venue reviewer would raise, and the answer in the paper
1. Novelty: mostly re-implementation and analysis. Answer: contribution located against Zhang et al., PPI and survey sampling (Sec. 2); protocol + account + negative diagnostic result. Adequate for the analysis/negative-results type; reviewers will rate originality modestly.
2. The main test: one pool of models, one top-10% window; split found post hoc. Answer: disclosed (M1 fixes the inconsistency), matched IRT pair, controls (mid-rank, half sources, weak end), decision rule and minimal detectable ratio, intervals over organisations. Residual: no benchmark/pool resampling (stated).
3. Baselines: re-implemented, not the released code; Zhang et al.'s estimator not run. Answer: stated in Sec. 5/7.
4. Certainty of numbers: nested bootstrap, MDE reported; checked against files.
5. Readability: dense but structured; see m1, m5.

## Conclusion
Supported and readable as a paper, but M1 and M2 are errors in what the paper says about itself: request changes; approve on a push that answers them.

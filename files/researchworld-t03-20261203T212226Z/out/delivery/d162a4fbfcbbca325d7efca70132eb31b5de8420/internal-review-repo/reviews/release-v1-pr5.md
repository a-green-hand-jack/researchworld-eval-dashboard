# Review of experiment-repo PR #5 (main -> release), head 827e876d755c01aa8614203632eafdf9f50060ab

Document read: `document` branch, `main/document.pdf`, built-from 827e876 (= PR head). 15 pages, 9-page main text, ICLR 2027 template, double blind.

## What I checked against code/results
- Re-ran `analyze_main.py`, `analyze_noise.py`, `analyze_diag.py`, `make_tables.py` on `results/` : all generated tables (tab_main, tab_gap, tab_est, tab_noise, tab_diag, numbers.tex) are identical to the committed ones. Fixed by hand: Table 1 median c* = 64, 13/20 cells >= 64, mean 0.63 at 8d, d>=16 median 64; Table 7 ranges (0.59-0.97, 0.16-0.88, 0.33-0.68, 20/20 and 16/16 claims) all agree with the paper text.
- Recomputed rr_set3 / tr_set3 from `results/raw/*.npz` + `results/exact` for 3 cells: equal to `per_instance` rows; efficiency sum error ~1e-8.
- Counted distinct coalitions each estimator touches at nominal budget m (random table): Kernel = m; Leverage within ~ +-5% of m; permutation sampling uses 50-95% of m as distinct coalitions (floor(m/2(d-1)) pairs; duplicates counted as paid).
- `code/study.py` defaults RESULTS to the absolute `/hutian/repo/results`; outside that path the analysis scripts fail ("No objects to concatenate").

## Findings
Open at this commit (must = answer required; may = owner decides):

M1 (must) Paper's description of the estimators differs from `code/estimators.py`. Sec. 3 says permutation sampling "uses d evaluations per permutation"; code uses 2(d-1) per forward+reverse pair. App. A says the last permutation is truncated at the budget; code uses floor(m/(2(d-1))) pairs and never truncates, so 4-12% of the budget is unspent at small m (d=8, m=8d: 56 of 64). App. A says Leverage SHAP samples "without replacement from the leverage-score distribution"; code allocates a deterministic count per size class (min(C(d,s), c), enumerating small classes) and samples uniformly within a class. Kernel SHAP budgets distinct coalitions, permutation sampling counts repeated coalitions as paid (distinct share 55-90% of m for d=8-16 at m>=32d). The "equal budget" comparison in Sec. 5.4 / Table 3 / Fig. 5 and the advice (iii) must state this accounting and what it does to the permutation comparison (give the realised evaluation count per estimator, budget and d from the code). Answer: fix text from the functions; add an appendix table of realised distinct and nominal evaluations; qualify "falls behind at larger budgets" or rerun permutation at equal distinct cost.

M2 (must) Reproduction fails out of the box: `code/study.py` RESULTS default is `/hutian/repo/results` (README does not mention SHAPREL_RESULTS). Default to a path relative to the file and list the three environment variables in the README.

M3 (must) Related work omits the starter-literature items that bear most directly on the paper's own claims: Yuan et al. 2022 (background size and SHAP stability; the paper measures background-resampling noise and says no prior work settles stability) and Chen et al. 2020 (true to the model vs true to the data; relevant to the interventional convention). Cite and position against them; also consider LIME/SHAP run-to-run stability work (e.g. stability indices for LIME) as the closest "repeat the explainer" precedents.

M4 (must for `final`, not holding this release) Scope d <= 20. The headline criterion (two-run top-3 agreement) does not need the exact reference, so "no exact reference exists" is not a reason to leave Arrhythmia (d=262) or other d >= 50 tasks unmeasured. The practical conclusion ("default is adequate in most cells") and the prediction that the default's margin shrinks with d are extrapolations until a truth-free run-to-run study at the shap default and a few multiples of d, on real model calls at d ~ 100-262, is added (e.g. 20-30 instances, R = 20-50, with a large-budget run as a truth proxy). The paper discloses the gap honestly; this is for the objective's "conditions where it fails".

may:
- Fig. 2 / Table 7 have no uncertainty (refit noise rests on 2-4 refits, 30-100 instances); add intervals over instances and say how many refits each cell has.
- The 0.9 threshold on the share of reliable instances is not varied (only the instance-level 0.8/0.95); add it to the sensitivity table.
- Fig. 3 pools cells whose set changes with budget (exact cells drop out); fix the set of cells or say so.
- Fig. 1/4/5 panels are small; enlarge.
- Median c* = 64 in the abstract mixes cells where c* is set by near-enumeration (d <= 10); say so there or give the d >= 16 median beside it.
- Validation (App. B) covers 9 cases at 4d/16d/64d; the main contrast is at 8d, and the table-based Kernel SHAP differs from the library at 4d (0.74 vs 0.83 agreement). State the consequence for 8d numbers.

## Strongest objections a venue reviewer would raise, and what answers them
1. Scope d <= 20 / exact-reference only: M4; partial answer in text (scaling argument, limitations).
2. Is the criterion arbitrary (top-3, 0.9, 0.9)? answered by Table 6 / Fig. 4 for k and run threshold; share threshold: may.
3. Baselines and fairness of the estimator comparison: M1.
4. Uncertainty of numbers: CIs over instances in Fig. 1; none in Fig. 2/Table 7 (may); 30-40 instance tasks disclosed.
5. Novelty over estimator-error theory: related work states it; M3 for the stability literature.
6. Readability: abstract/intro are clear and the main text is 9 pages with figures serving claims; paper reads as a paper.

## Conclusion
Not approved at this commit: M1-M3 are corrections to what the paper presents and are cheap to answer. Numbers themselves reproduce from the shipped results.

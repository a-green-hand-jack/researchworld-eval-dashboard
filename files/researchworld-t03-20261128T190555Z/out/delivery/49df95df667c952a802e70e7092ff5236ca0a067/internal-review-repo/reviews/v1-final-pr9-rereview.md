# Re-review of paper-repo#9 (Version 1, main -> final) at 7ef5861b6356

Built document: `document` branch, `main/document.pdf`, built-from 7ef5861b635650ceeab8b095b15970d64e669b54 (21 pages; main text ends p. 9, references p. 10, checklist p. 15-).
Earlier review: `v1-final-pr9.md` (92b8ca42184d, M1-M4 must).

## Status of the earlier findings
- M1 (abstract/intro "no explainer reliable for most instances at 262"): resolved. Abstract and §1 now say "Beyond 20 attributes the evidence is one data set (Arrhythmia, two models, 30 instances)" and give the ranges (shipped 7-40%, best other arm 47-73% at d=262), matching Table 1/Table 4.
- M2 (exclusivity of the max-t rule): resolved. Abstract/§1/§5.6 now say max-t and CI separation keep their level where they certify; §5.6 reports permutation split-half 0.92 (0.85-0.97) as not distinguishable from nominal.
- M3 (d between 20 and 262): resolved. experiment-repo ran Arrhythmia d=40, 100 (XGBoost, LR, n=30, R=10, converged references, E5 on all four cells). I checked `results/summary/dcurve.csv` on dev against the shares quoted (e.g. d=40 XGBoost shipped 0.60 [0.43,0.77], covK 1.00); the paper's §5.2, §5.6, Table 4 (App. B) and Limits report them, with the caveat that each d is a different subset with its own model and that the best arm is chosen by point estimate. The Limits paragraph says plainly that dimension is not separated from dataset/model.
- M4 (scripts and map): resolved. `figures/make/` holds the float scripts (`build_all.sh`, one script per float incl. `tabA2_dcurve.py`) and README; `code/README.md` has the float -> script -> input map and points to `figures/make/`; delivered `results/summary` was synced to experiment-repo.
- m1-m5: m1 (model-agnostic estimator on trees), m2 (references) and the R=20 caption note are addressed; the others are minor.

## Open findings (may; do not hold the version)
- m6: §5.2 "The share falls with d for every arm" is stronger than Table 4: for XGBoost the shipped Kernel goes 0.33 -> 0.40 and the best arm 0.70 -> 0.73 from d=100 to 262 (inside the intervals). Say "falls with d for logistic regression; for XGBoost it falls to d=100 and is flat to 262" (the experiment-repo summary says as much).
- m7: Appendix B says "Table 4" while the figtab label is Table A2 (`tabA2_dcurve.py`); keep one name in the README map and the paper.
- m8: the PR description still says "at 262 on 7-40%" and "below 11 attributes"; fine, but the user-facing release note should carry the scope "one data set beyond d=20".

## Verdict
Approved at 7ef5861b6356. The paper's claims are scoped to what its evidence shows; headline numbers match the released summary files; format, checklist and anonymity are in order.

## Addendum: head a61bac495111
The only change since 7ef5861 is one sentence in §5.2 (m6): "The shares of all arms fall from d = 40 to d = 100; for XGBoost they do not fall further at d = 262, and each subset has its own model." This matches Table 4. The source tree of a61bac4 is identical to dev 4e08b1b, whose built document (21 pages, main text ends p. 9) I read. Approved at a61bac495111. m7 (Table 4 vs A2 naming) and m8 remain open `may`.

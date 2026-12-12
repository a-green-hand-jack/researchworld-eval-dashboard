# Review of paper-repo#12 (Version 1, main -> release), built-from c89d45c313d8

Document read: document branch `main/document.pdf` (32 pages: 9 main, references, appendix, checklist), checked against
`results/tables`, `notes/paper_numbers.py` (rerun: its output agrees with the quoted numbers except where listed) and `code/src/measures.py`,
`tables.py`, `assemble.py`.

Conclusion: **changes requested** (4 `must`, all cheap to answer; no new experiment needed except the R-matched recomputation in F1).

## What holds
- Question, protocol (tie rule, Clopper-Pearson cell test, verdicts) and the three-way noise comparison are a clear, useful contribution; the paper is honest about the 5% tie rule making non-tied pass shares near-trivial (limit iii) and about the permutation stand-in.
- Rechecked against the tables and matching: Table 1 min-budget counts, 5.4 counts (10/1/1, 6/2, 5 of 8), tie-fragility pooled counts (332/888; 61/14; 55/7), ratio 0.05-0.46 (median 0.12), 0.05-0.50 vs background, doubling effects, AUROC ranges, adaptive 0.005 / 76% / 35% / 7%, singular 16-22%, Table 15 10x shares, A.1 sweep counts.

## Findings
**F1 (must) The 0.95 "agreement" threshold is unanimity, and it is not on the same terms across cells or between noise and bias.**
`measures.py` averages over C(R,2) distinct pairs. One deviating run among R gives (R-2)/R pair agreement: 0.80 at R=10, 0.90 at R=20, so "all-pairs agreement >= 0.95" passes only if all R runs name the same feature (R<=39). Checked on `instance_agreement`: for the eight default cells the share >=0.95 equals the share ==1 in all eight. Consequences the paper does not state:
 (a) Abstract "runs agree on the top-1 feature for 84 to 98% of instances" and 5.2 "same top-1 in at least 95% of the pairs" describe a unanimity share, not an agreement rate (mean all-pairs agreement is 0.945 to 0.991 in these cells).
 (b) ACSPublicCoverage cells use R=10 and German cells R=20 (Table 10), so German is held to unanimity of twice as many runs; German LR/MLP 0.84 against ACS 0.93-0.98 (Table 5) and the German-vs-ACS contrasts are confounded by R.
 (c) Tables 6/11 "noise vs bias": the bias criterion is a share of runs equal to the reference >= 0.95, which tolerates one deviating run at R=20 but none at R=10. This is why bias exceeds noise on German (0.96 vs 0.86 at 2d) and equals it in every ACSPublicCoverage row (e.g. 0.53/0.53). The two columns are not compared on the same terms, and the sentence "noise beside bias" cannot be read as variance versus bias.
 Answer: say in Section 3 that at R<=39 the threshold means all runs agree; reword the abstract and 5.2; recompute the German and noise/bias numbers on a common R (subsample 10 of the 20 runs, which the raw runs allow) or use one rule for both columns (e.g. share of runs matching, same tolerance); report the mean all-pairs agreement beside the unanimity share.

**F2 (must) Statement contradicted by Table 1.** 5.4 "At 2d no d>=12 cell passes" but Table 1 and the same paragraph give top-3 passing at 2d for ACSPublicCoverage LR (2d‡; GMSC LR at d<=11 too). Scope it to top-1 (or say the 2d top-3 passes use the minimum-norm solve).

**F3 (must) Abstract number.** "unresolved in three, where 75 to 94% of instances are near-tied": the three inconclusive top-3 cells (ACSPubCov MLP, German LR, German MLP) have 76%, 90%, 94% tied; 75% is ACSPubCov GBDT, a passing cell. Write 76 to 94, or "75 to 94% across the eight cells".

**F4 (must) Checklist item 7 (statistical significance)** says "the adaptive-budget comparison carries none, and says so" but Fig. 6c / Section 5.6 report cluster-bootstrap intervals for it, and it gives B=2000 while Section 4 uses 2000/1000/500 by quantity. Correct the justification.

### `may`
- M1 Figure 1 (the central figure, 20 panels at 3.9 in) is small; axis and in-panel text is hard to read at print size. Fewer panels in the body (the d>=12 rows, d<=11 to appendix) or a taller figure.
- M2 Contribution bullet 2 "map of the shipped Kernel SHAP and permutation defaults": the permutation default is judged on a stand-in; the library rows themselves (Table 6, A_P default, 14-27 non-tied instances) are all inconclusive by the paper's rule. Say "stand-in for the permutation default".
- M3 "Thresholds, the tie rule and the verdict rules were fixed before any result" (intro, Section 3): the budget solver was changed after the pilot, arm B was extended to the full German test set and 600 ACS instances after the top-3 power problem showed (Table 10), and the stand-in default rule at d<=11 and the min-sufficient rule were added/clarified later. Say which parts were fixed first.
- M4 Abstract/5.6/discussion: "adaptive second run gains only 0.005" is a mean over a grid of 203 arbitrary policies (-0.017 to +0.037, 35% with interval above 0); it is not an estimand. State the range and that the effect is small and policy-dependent.
- M5 Section 4 says a reference is computed for every explained instance; A.6 says the two d>=12 MLP cells have none in the diagnostics study. Reconcile.
- M6 Record-like phrasing recurs ("was not run", "we did not implement", "We make no comparison") in Sections 2-4; move to A.13 once.
- M7 README script map numbers figures differently from the paper (README Fig 3 near-ties = paper Fig 2; README Table 2 = paper Table 11). Align.

## Strongest reviewer objections and what answers them
1. Novelty/triviality: "non-tied instances reproduce" follows from the tie rule. Answered in part: unconditional shares and the tied stratum are reported (Table 5), Fig 2 shows agreement against the gap, limit (iii) says so. The contribution stands as a map of where the shortfall sits; F1(a) must be fixed so the unconditional number is read correctly.
2. Generality: the shipped defaults sample on two datasets (d=18, 20), one trained model per family, MLP N=120 and top-3 undecided in 3 of 8 cells. Cannot be answered by more text; it is scoped in the abstract, Section 6 limit (i)-(ii), and is a limitation of what the supplied data allows (only German and ACS reach d>=12).
3. Baselines: Goldwasser-Hooker and Covert-Lee SE are not implemented. They are different targets (stated in Section 2); the within-run diagnostics are compared against budget-only, margin, gap and oracle rows. Acceptable for a release version; a final version would benefit from the Covert-Lee SE row.
4. Certainty of numbers: exact intervals reported; R confound is F1.
5. Readability: dense but organised; F1 and M1 are the main reading problems.

## Not checked
Refits of the grid were not rerun (about 26 CPU-hours); numbers were rechecked from `results/tables` only.

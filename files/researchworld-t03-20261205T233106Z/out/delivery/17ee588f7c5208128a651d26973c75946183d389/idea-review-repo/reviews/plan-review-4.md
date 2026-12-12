# Review 4: Outline rev. 11 against the three analysis additions (experiment-repo#6, PREREG Changes (m))

Checked on `paper-repo` dev, `results/`: `ownbg_summary.csv`, `l2_threshold_curve.csv`, `mechanism_after_budget.csv`. Numbers below are re-read from those files.

## Verdict
The three additions answer what the review asked, from stored runs, with CIs. They change four statements in the Outline.

## Points for the Outline (story-repo)
1. **§11 point 2 predicts the wrong thing.** It says a looser tolerance (0.20–0.25) "would flip German cells". The curve says no: at 0.20 no `shap_default` cell is sufficient (German RF is `depends`, CI lower bound 0.765); at 0.30 German RF alone is sufficient and German XGB is borderline (lower bound 0.79), LR/MLP depends. "All nine fail" holds at 0.10 and 0.20 and 8 of 9 at 0.30; `shap_l1off` is 1.00 at all three. Say this, and drop the flip prediction. The curve also makes the split stronger: it is not a tolerance artefact for the default, and the selection-off result does not depend on it.
2. **Protocol R: the sampler is not the main shortfall, the target is.** Against its own background's φ* the default is sufficient in 28 of 30 cells (German LR/XGB borderline, 0.92); against φ*_R (K_ref=1000) 4 sufficient, 20 borderline, 6 depends. The own-background game is itself 0.09–0.13 rel-L2 from φ*_R, so at tolerance 0.10 no sampler, exact or not, passes the explanation-level criterion under R. State this next to the exact-game K study (K=100 vs K=500), and say which target is the headline: a user holding one explanation of one background-K=100 game is the "own" target; a user who wants the model's attribution is the "ref" target. Both are reported; neither is called the truth. German MLP is not in the split (not run, d=20): say so wherever the 30 is used.
3. **H3 and C3 against budget.** Pooled below the default, budget (log m/d) alone has AUROC 0.939 and margin/SE 0.938 (difference −0.001); observable margin/SE is 0.004 below budget. So "margin/SE separates far better than d, model class or confidence" is true only against those comparators, not against B. What carries C3: (a) within cell×budget AUROC 0.68 oracle / 0.77 observable vs confidence 0.57 / 0.54; (b) margin/SE adds +0.021 AUROC and +0.11 McFadden R2 over model+dataset+explainer+B; (c) at the library default only, 0.865 vs 0.761 for m/d (+0.104 [0.075, 0.135]). Lead C3 with (a) and (b). For (c) say that across the nine stochastic cells m/d is a cell label (one value per cell), the CI resamples instances only, and the comparison is across nine cells. All are in-sample on the same stored runs; the CIs use 100 draws for the R2/AUROC gains (said once in the appendix).
4. **C4 stays a sentence, now with a number.** The observable margin/SE adds nothing over knowing the budget in the pooled set; its use is ranking instances inside one budget. That is the whole diagnostic claim; "flags a bad run" is not claimed.

## What stays as it is
Review 3's six items. The three-senses split, the selection-off result and the borderline reporting are unchanged by the additions.

## Still pending (re-review when they land)
German MLP `conv`/`enum20` reference checks and the German MLP background study (C1/C5 wording for German MLP); the paper and the reproduction notes (`code/README.md`).

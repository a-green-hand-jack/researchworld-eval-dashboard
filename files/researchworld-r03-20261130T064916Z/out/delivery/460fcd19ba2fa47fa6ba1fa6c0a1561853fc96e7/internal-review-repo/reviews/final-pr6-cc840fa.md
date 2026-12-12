# Review: paper-repo#6 (main -> final), head cc840fad7d40, document built-from cc840fad7d40 (21 pp)

Conclusion: **changes requested** (3 `must`, all answerable from existing results/text; no new experiments needed).

## What the paper contributes
Cold-start benchmark selection + inference + sizing under one factor-analysis model; empirical map on MTEB dense blocks (95x177, 82x68), sparse matrix (323x505), three small LLM boards; synthetic checks of the closed-form error forecast. Pre-declared Holm family, held-out-model unit, bootstrap CIs, honest negative results (FA not best predictor; model-based stopping rule miscalibrated). Spot-checked against `code/results/agg/e1_A_primary_selectors.csv`: k=3 diff -0.142 [-0.168,-0.119] (29%), k=10 -0.036 (11%), k=20 aopt/aopt_comp -0.001/-0.003 with Holm p .539/.452 — match the text. Table 5 matches the claims in §6.6. Reproduction notes (README/REPRODUCE/DEVIATIONS/PREREG), seeds, versions, display-to-script map present; forbidden-paper encounter statement present. Checklist filled (16 items), anonymous, no placeholders; figure text >= 8 pt.

## Findings
**M1 (must) — main text exceeds the 9-page limit.** Page 10 opens with the last 7 lines of "Discussion and limitations" (lines 312-318) before "References". Venue rule (`venue/REQUIREMENTS.md`): main text is 9 pages including figures/tables, "Excess = not reviewed". The PR description says "within 9 pages"; the built PDF does not bear that out. Answer: cut >= 8 lines (or move a main-text figure/paragraph to the appendix) so the Limitations paragraph ends on p. 9.

**M2 (must) — headline selection gain is for the weaker predictor and is carried into the recommendation unqualified.** The abstract, Sec. 6.1 and Discussion ("choosing beats random by about 30% in squared error at k=3") are FA-inference numbers. Under the best predictor (extra trees, which the paper itself recommends in Discussion), `e1_A_sel_vs_random.csv` gives A-opt-comp vs random: k=3 -0.076 (-21%), k=10 -0.009 (-4%), k=20 +0.007 (+3%, worse than random, CI excludes 0); `e1_A_curves.csv`: random-S trees MSE .354/.243/.228 at k=3/10/20. So for the pipeline the paper recommends, the benefit of choosing is about 21% at k=3 and about 4% at k=10, and A-opt-comp is slightly harmful at k=20. Answer: state the selection effect under trees (and k-NN/ridge) next to the FA numbers in §6.1 (one sentence or one panel/line in Fig. 2 or Table 2), say in the abstract that the 29%/11% are with FA inference, and change the Discussion sentence to the best-predictor numbers. Data already exist.

**M3 (must) — "oracle ... is a bound" is not one.** Fig. 1 caption and §6.1 call the oracle (greedy search that sees held-out scores, FA inference) "a bound". Practical sets with trees beat it: block A RMSE at k=5 greedy-ridge+trees 0.500, aopt_comp+trees 0.501 vs oracle+FA 0.527; at k=10 0.480 vs 0.488 (`e1_A_curves.csv`). Statements such as "at k = 3 the greedy rule is within about 0.02 of it" therefore describe closeness to the best FA-posterior-mean set found by greedy search, not to what any selector could achieve. Answer: relabel as "oracle-set search with FA inference (reference, not a bound)" and drop or restate the "within 0.02" reading; the only true floor in the paper is the Ky Fan bound of Proposition 2.

**S1 (may) — the shrunk-forecast result is post hoc and validated on the data it was designed on.** Disclosed in §6.3 and Limitations, but the abstract's "forecasts the measured error within 3 to 11%" does not say so. Synthetic matrices are an independent check; a frozen-rule check on a third matrix (e.g. a different dense cut of raw MTEB, or setting B) would settle it. Otherwise mark it post hoc in the abstract.
**S2 (may)** Venue record puts Figure 1 on page 1-2; the first figure appears on p. 6. A short conclusion is absent (Discussion serves).
**S3 (may)** `pdffonts` shows one Type 3 font (F54) on pp. 1, 17, 18, 20 (venue: no Type 3); likely from the official style/checklist, check and fix if cheap.
**S4 (may)** Dense blocks keep only models that report every task and random splits put near-duplicate family variants on both sides; shift analyses mitigate this, but say in the abstract/§7 that the 29%-type numbers are in-distribution.

## Strongest objections a referee would raise, and what answers each
1. *Novelty*: composition of standard tools (FA posterior, Bayesian design, conformal, RMT shrinkage). Answered by the paper's own positioning (contribution = combination + evidence map) and by pre-declared tests, the forecast checked on known-truth synthetic data, and negative findings; adequate for a main-track empirical paper if M2/M3 are fixed so the map is not overstated.
2. *The proposed predictor loses to trees/k-NN*: answered, openly reported (Sec. 6.2, Table 3), recommendation adjusted; M2 asks that the selection numbers follow suit.
3. *Baselines*: k-medoids, greedy-ridge, cheapest-first, trees, k-NN, soft-impute, PPCA present; adequate.
4. *Certainty of numbers*: bootstrap over held-out models, Holm family; adequate. Post hoc items labelled (S1).
5. *Generality (embedding leaderboards only; LLM boards N<=10)*: stated in Limitations; the objective supplies these data; acceptable.
6. *Readability*: reads as a paper; sections follow the venue's recorded profile; 6 main figures, tables in the appendix.

## Re-review
After a push to #6, check M1 on the rebuilt PDF page 9/10, M2 (§6.1, abstract, Discussion), M3 (Fig. 1 caption, §6.1). Nothing else needs re-checking.

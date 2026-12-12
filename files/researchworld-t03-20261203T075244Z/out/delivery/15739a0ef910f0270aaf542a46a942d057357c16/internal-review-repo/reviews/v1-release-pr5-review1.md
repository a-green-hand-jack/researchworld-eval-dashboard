# Review 1 of Version 1 (release), paper-repo#5, head 2ff90aa4a651 (paper text identical to 75dcfc75208a; the later commit adds German results/code)

Read from the system-built document (`document/main`, built-from 75dcfc75208a, 26 pages, main text to p.9, NeurIPS 2026 format, checklist present), then checked against `results/` and `code/` at 2ff90aa.

## What the paper contributes
A measurement protocol (pre-set instance- and configuration-level criteria; top-3 set and relative L2 error against exact Shapley values) applied to five sampling estimators, four model types, four enumerable datasets (d = 8..20) plus a d = 279 check. Findings: magnitudes are easy, top-3 sets are not; failures are near-ties predicted by gap in noise units; one larger run beats the mean of three; coalition noise is smaller than background/retraining noise. Contribution is clear and the verdicts are honestly scoped and bounded by a threshold-sensitivity table.

## Checked against results/code (all reproduced)
- Verdict counts per estimator (14/13/30/1/0 sufficient; 54/57/43/94/108 insufficient; 108 = 104 enumeration cells + 4 Arrhythmia-XGB) from `cells_*.csv`; 482 not sufficient, 71% rank-binding; 75% certain at both interval ends.
- Table 2 entries (all 5 estimators x 5 datasets x models) recomputed from cells: identical.
- KernelSHAP rank-criterion shares at m = 200/500 (89/87/73/69; 84/81), magnitude shares, m = 100 error medians, default-budget ranges: match.
- P(top-3 wrong | gap in noise units) bins recomputed from `instance_level_*.parquet` (149,600 rows): 0.48-0.58 / 0.08-0.11 / <0.011 as stated.
- Equal-cost differences (-0.15/-0.14/-0.02 Pima, -0.15/-0.17/0.00 ACS-Income, -0.48/-0.59 at m = 20) and noise-source numbers (0.02-0.03 vs 0.11-0.12 vs 0.28-0.44 etc.) match `e4_equalcost_*.csv`, `noise_sources.csv`.
- Permutation/MC "whole pair/round, first always taken" (556 > 500) matches `estimators.py`. Thresholds were fixed in the Outline (07:58 UTC) before the first pilot results (08:21).

## Findings
must
1. Fig. 4 (and Fig. 9): sign convention contradicts itself. Caption and text: difference = mean-of-3 minus single-3m, negative = single run better (text: "-0.48"); the plotted figure carries the annotation "Δ = 1 run of 3m minus mean of 3 runs of m (>0: single run better)" and plots +0.5 at m = 20. Make figure, caption and text use one convention. (figtab-repo / paper-repo)
2. Fig. 5 caption says "Pima (a, b) and ACS-Income (c, d)"; the figure has two panels (a, b) with both datasets as colours. Correct the caption. (paper-repo)
3. The delivery omits the scripts that make every figure and table. Appendix D says "the scripts that produce every figure and table ... are released with the paper"; `figures/README.md` points to `figtab/*.py` in figtab-repo, which is not in the delivered tree, and `code/REPRODUCE.md` has no figure/table-to-script map although the objective (deliverable 2) and the root README promise one. Deliver the generators under `figures/` (or `code/`) with the map, or the claim is false. (figtab-repo, experiment-repo for the map in REPRODUCE.md)
4. Appendix D: "35 CPU-hours ... as logged by the scheduler"; `results/compute_log.csv` sums to 37.3 CPU-h, with two German tabulation jobs (9,827 s and 7,691 s wall) without recorded CPU time. State the logged total and the unrecorded jobs. (paper-repo from experiment-repo)
5. Scope of the equal-cost and averaging claims. Abstract ("Averaging three runs does not beat one run of triple budget") and intro bullet 3 ("More runs are not the remedy") are unscoped; the evidence is Pima and ACS-Income (d = 8, 10), m <= 200, three estimators, where the paper itself says enumeration is the better alternative; at d = 16, 20, the regime the paper calls informative, nothing was computed, and at m = 200 the gap is already -0.01..-0.02. Either state the scope in abstract and intro (and in the Discussion advice "spend on one larger run") or run E4 on ACS-Employment/German (extra budgets are cheap next to tabulation). (experiment-repo for a run; paper-repo for wording)
6. Abstract and intro present the gap-in-noise-units predictor "without the exact value" (AUC 0.98) without saying it is computed from all 30 repeated runs; with 3/5/10 runs it is 0.89-0.90/0.93/0.96 (Section 5.2). State "from 30 runs" there, so a practitioner is not led to read it as a single-run diagnostic. (paper-repo)

may
7. Abstract and first-bullet are very dense (budgets per model per dimension in one sentence); lead with the three findings and move the per-dimension ranges to Section 5.1.
8. The shap-default claim ("at the margin") is made for the library, but our re-implementation was validated against shap only for m <= 200 at d = 8, 10 (5% tolerance); say so where the claim is made or extend E0 to one d = 16 / m = 2000 check.
9. Related work: add Chen et al. 2023 (Algorithms to estimate Shapley value feature attributions, Nature MI), Castro et al. 2009 (Monte Carlo Shapley), and explanation-fragility work that uses top-k overlap (Ghorbani et al. 2019; Alvarez-Melis & Jaakkola 2018); only cite what was actually read.
10. `results/README.md` says the permutation and MC estimators "never exceed m"; the paper and code say they can (556 > 500; 30 and 38 at m = 20). Fix the data dictionary. `figures/README.md` still lists F2/F4 inputs without German.
11. Several figures (Fig. 2, 5) carry small type at placed size; Fig. 2 bands are model ranges, not uncertainty (stated in the caption).

## Strongest objections a venue reviewer would raise, and what answers each
- Novelty (estimator error is well studied): answered by the decision-level protocol, the near-tie/noise-unit result and the noise-source comparison; positioning in Section 2 is adequate; add the missing references (9).
- Arbitrary thresholds: pre-set (Outline timestamp), Table 3 shows budgets move by 2-4x with the thresholds and the paper says so.
- Main claim tested only where exact values exist (d <= 20, <= 0.5% of coalitions; d = 279 XGB with 30 instances): disclosed in Limitations; the headline is stated for those settings.
- Baselines: own implementations of five estimators, validated against shap (5%); finding 8.
- Certainty: cluster bootstrap over (model seed, instance); German has 40 instances and 2 seeds, disclosed.
- Readability: dense but organised; finding 7.

## Conclusion
Not approved at this head: findings 1-6 (`must`) are small and each has a direct answer; the research, numbers and scoping otherwise hold up against the code and results.

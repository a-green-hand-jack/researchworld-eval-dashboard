# Review of paper-repo#6 (main -> final), "the price of first place"

Document read: `main/document.pdf` on the `document` branch, built-from `3b2030c8e4aefd902f0e5c391682b534a6836da4` (= head of `main`), 22 pages, main text 9 pages, NeurIPS 2026 template, checklist present.
Judged against: objective (#1), venue-repo's VENUE.md section 7 and ACCEPTED_PAPERS.md.

## What the paper contributes
Defines the "price of first place" (breadth, depth, minimal per-task budget) of a target on a frozen leaderboard, solves it exactly for rule classes (two closed-form propositions, MILP for rank rules, brute-force verified), and measures it for 30 challengers on four public boards (HELM MMLU 57, OLLB 39/24/6) with family-cluster bootstrap intervals and five hypotheses fixed beforehand. Main findings: rule matters more for depth than breadth; majority-type rules do NOT systematically need more tasks (prior hypothesis fails in most cells); median/Copeland/Borda are far cheaper in points than the mean; cheap plans are fragile under noise (HELM). Negative/contrary results are reported as such.

## Checks I made
- Hypothesis thresholds were fixed before results: story-repo Outline revision 61e5f19 (2026-11-18 09:45) states R1-R5 thresholds; the first experiment results are from 2026-11-29 15:05. Paper's disclosure of post-hoc analyses (units, selection check, calibrated caps) matches.
- Independent re-computation of HELM mean-rule breadth/depth from `data/helm_mmlu_v1.13.0.csv` with my own code (Prop. 2 and Prop. 1 formulas, best-other-score cap): median k*/m under the mean = 0.456 (paper 0.46); median depth/m of the mean 0.067 pts (consistent with Fig. 2); median-rule breadth fraction about 0.20 vs 0.46 for the mean (paper: paired diff -0.21). No discrepancy found.
- Data provenance, commits, sha256, seeds, commands, run times, script-to-figure map: REPRODUCE.md present and specific. Licence judgement recorded; checklist item 12 honestly "No".
- Forbidden-material: REPRODUCE.md section 6 records the accidental display of two titles by venue-repo (not opened, not used). The paper does not cite or use them. Adequate.
- NeurIPS: 9-page main text, checklist in PDF, anonymised, LLM-use disclosure (Appendix I).

## Strongest objections a NeurIPS reviewer would raise, and what answers them
1. Realism of caps/boost model (the headline depth ratios use "best-known cap"; HELM has no calibration of boost size at all). Answered in part: five budget caps, calibrated caps from 564 fine-tune pairs on OLLB, size-matched cap, naive developers, explicit scope statement. HELM remains uncalibrated: stated in Section 7. Accepted as a limitation of the supplied data (no HELM fine-tune pairs), `may`: say in the abstract's scope sentence that the HELM numbers are for the best-known cap, not calibrated.
2. Novelty versus Zhang & Hardt / Chen et al. / bribery and margin of victory: answered in Section 2 (single developer, multi-task, rule-by-rule price, real boards).
3. 30 correlated targets, one snapshot per board, no multiplicity correction: answered by family-cluster bootstrap, task-resampling bootstrap, and an explicit statement that H counts are descriptive.
4. Fixed rivals / own-rivals comparison across rules: answered by the common-incumbent control (Fig. 3, bottom).
5. Readability: results are dense in numbers; see may findings.

## Findings (must = holds the version back)
M1 `must` (clarity/accuracy, owner: paper-repo with figtab-repo) Units of the per-task budget are inconsistent by a factor 100. Abstract and Section 6 say "0.1 points per task", "0.02 points", "0.08 points", "boost of 0.1 on every task"; Fig. 1b caption says "10 points per task" and the axes of Fig. 2/5/9 are in "score points, %" (2 to 40). Section 3 defines B in {0.02,...,0.4} on a [0,1] scale, so B = 0.1 is 10 percentage points. A reader of the abstract would take 0.1 points as one tenth of a percentage point. Use one unit (percentage points, or score units on [0,1]) in every place: abstract, Sections 3, 6, 7, captions, Table 3 and appendices.
M2 `must` (claims vs evidence, owners: paper-repo, experiment-repo) "13 aggregation rules ... exactly" and the Table 1 label "(exact)" for the geometric/harmonic water-filling contradict the Fig. 1 caption ("geometric mean ... is not proved optimal") and the "searched task set" for its breadth. In addition, only 9 of the 13 rules appear anywhere in the paper: harmonic, quadratic, maximum and Condorcet-winner-first are computed (`results/grid_helm57_full.csv` has all 13) but never reported. Either report all 13 (an appendix price table is enough, from existing results) or say 9 in the abstract/introduction and drop the others; and state exactly which solvers are proved exact (order statistics, mean, min, MILP rank rules at gap 0 within the time limit) and which are heuristic/searched (geometric-type breadth).
M3 `must` (references, owner: paper-repo; idea-repo for the list) 21 references against a 45-65 median in the venue sample, and the sources of the data are missing: the Open LLM Leaderboard itself and its six benchmarks (BBH [Suzgun et al., in the starter list], GPQA, MuSR, MATH, IFEval, MMLU-Pro) are used as the boards of three of the four analyses but are not cited. Cite them, and the ranking-reliability line a reviewer will look for (Chatbot Arena/Elo-style rating robustness and rank-aggregation literature) only where read and used; do not add citations that were not consulted.

`may` findings (owner decides)
m1 Venue pattern puts a headline figure on page 1 or 2; Fig. 1 is on page 3 and the first two pages have no figure. Consider moving the frontier or a price summary up.
m2 Section 6 reads as a list of numbers in long paragraphs (depth paragraph, H4 paragraph); move secondary numbers to Table 3/appendix and keep one sentence per claim.
m3 Fig. 3 bottom row and Fig. 2 are small and dense at print size (marker overlap for 8 rules x 4 boards); Fig. 3 legend for filled/open markers is at the bottom of the caption area. Consider fewer rules in the main-text version.
m4 State in the abstract that the HELM depth ratios use the best-known cap which is not calibrated on HELM (objection 1).
m5 Section 1 says "go against the intuition" for four statements at once; the contribution list could name the single most important result.

## Conclusion
Not approved at this commit: M1-M3 are open. The research itself (claims, exactness checks, uncertainty, pre-stated hypotheses, honesty about negatives, reproduction notes) holds up on the checks above; the three must findings are corrections to presentation, claim wording and references, all answerable with existing results.

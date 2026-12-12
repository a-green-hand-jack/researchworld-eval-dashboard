# Review of Version 1 (paper-repo#7, main -> release), head e2be742beeff

Document read: `document` branch, `main/document.pdf` (built-from e2be742beeffb8ed96f7f8fdf66b0c1678c1e612 = the PR head), 21 pages, 9 main-text pages. Checked against `results/ct_*.csv` and `code/README.md` at that commit.

## What the paper contributes
No new selection method (stated). Contribution: a protocol (held-out organisations, common target set no rule can choose, margins fixed in advance), the measured error-versus-k curve and k*(eps) on MTEB (238 models x 328 tasks), designed vs random vs other selection/inference rules, a closed-form risk whose design term is validated and whose floor misfit (2.5x in MSE) is reported as unexplained, a synthetic/misspecification ladder, and scope sweeps. Negative and partial results are reported as such. Not yet in: the second matrix (Open LLM Leaderboard), stated by the PR.

## Verification against results (all matched)
Floor 5.06 (ct_curves); S6+P5 RMSE 10.09/8.21/7.41/7.14/6.92/6.65/6.38 and S0 11.67..6.87 (Table 1); gains and verdicts (ct_contrast); share of models improved 86-96% at k<=20; S1 worse by 1.3-4.0 at k<=8; k* = 8 [5,12], 32 [20,50], 50 [32,50], delta not reached (88% of bootstrap curves; ct_kstar); decomposition at k=20: 45.7 = 11.8 + 20.7 + 17.9 - 4.7; floor MSE 29.7 = 2.5 x 11.8; predicted-minus-measured gain +0.36 (k=1) / -0.03 (k=3). Figures 1-3 render legibly with labelled axes and legends; no placeholder or unresolved reference.

## Findings
`must`
1. Abstract, intro bullet and Fig. 2 caption: "the floor is about 5 points, 2.5 times what the factor model predicts". 2.5 is the ratio of mean squared errors (29.7 vs 11.8 points^2); in points the floor is 5.1 against a predicted 3.4 (ratio 1.5). As written the sentence is read as a ratio of the 5-point RMSE. Say "in squared error" (or give both) wherever 2.5 appears. Answer: a wording change.
2. References and related work are thin for the venue: about 23 references against a median of 63 (25th percentile 54) for accepted evaluation papers in `venue-repo`'s record, and the nearest prior work on cutting LLM evaluation cost across benchmarks and on the low-dimensional structure of model capabilities is missing. Add and position, after reading them, e.g. Perlitz et al. 2024 "Efficient Benchmarking (of Language Models)" (NAACL 2024, doi 10.18653/v1/2024.naacl-long.139), Burnell et al. 2023 "Revealing the structure of language model capabilities" (arXiv:2306.10062), Fluid Language Model Benchmarking (arXiv:2509.11106), and the item-response-theory / adaptive-testing work on language-model evaluation and on benchmark subset selection that the paper's own search finds; say for each how its target or protocol differs (and which could be a baseline). Only references actually read.

`may`
3. The abstract's claim about inference rules ("no other inference rule beats the factor model by more than that margin") rests wholly on an appendix table; the main text holds 3 items (Fig. 1, Fig. 2, Table 1) against 5-7 recommended by the venue record. A compact inference-rule panel or table in the main text would carry the claim.
4. Parts read as a record of the study: "added after the first contrasts", "chosen after seeing the gains", the pre-set margin that turned out unattainable told in the abstract, introduction and results. Keep one honest paragraph on deviations in the protocol and move the rest to the appendix.
5. The headline subset (154 of 238 models) is the models with at least 109 observed pool benchmarks, i.e. the best-covered models; say in the limits what this does to the numbers (the "all models" curve is in the supplement).
6. Eq. (4): the term called "noise" is psi_T + D_T(C), so it contains the design term at the full pool; name it accordingly. ||v||_T^2 in (5) is not defined.
7. Checklist item 8 gives only the hardware; add total run time and memory (the code README has times).
8. Figure text in Figs. 1-3 is small at print size.
9. For `final` (a `must` then): the objective asks under which data conditions the conclusion holds and is motivated by language models; one matrix of embedding models is not that. The Open LLM Leaderboard matrix (and whatever else the study adds), with the pre-set protocol, must be in the paper before `final`.

## Strongest objections a referee would raise, and what answers them
- Novelty: no new method. Answered in the paper by the honest framing; the value is the protocol, the curve and the negative floor result. Weak spot: related work (finding 2).
- The main test: the contrast is run on a common target set no rule can choose, over 50 splits, with organisation-held-out folds and bootstrap intervals; held to the code (verified above). Weak spot: restriction to well-covered models (3/5).
- Baselines: S1, S2, S4 (+ S3, S5, S7 on 20 splits) and P0-P6 are compared; adequate.
- Certainty: intervals everywhere; temporal/strength splits (13, 22 models) are flagged as indicative.
- Readability: dense but followable on first reading except the "2.5 times" sentence (1).

## Conclusion
Results are faithfully reported and the argument holds; two `must` items (1 wording, 2 references) are open. Request changes.

---

## Re-review at head 87a6f69 (document built from 87a6f69, 32 pages, main text 9 pages)

Decision: **approve** for `release`.

`must` 1 (the factor 2.5): resolved. The abstract, introduction, Fig. 2 caption and Section 6 now say "squared error", and the introduction and Section 6 give both ratios (2.5 in squared error, 1.6 in points; 5.4 against 3.4 root mean squares).

`must` 2 (references and related work): resolved. The reference list has about 76 entries (was 23), Section 2 and Appendix E position Perlitz et al., Burnell et al., Fluid Benchmarking (Hofmann et al.), the IRT and adaptive-testing work, cold-start, optimal design and scaling-law work, and say how each differs. The baselines not run are named.

New material checked against the result files: margin curve m(k) on MTEB (0.91 at k=8, 0.63 at 20, below δ only at 109; `margin_curve.csv`), Open LLM m(k) (0.83 and 0.96 at k=5 and 8, 0.30 and 0.81 at 13), the Open LLM floor ratio 1.08 (`olb/ct_decomposition.csv`: (24.99+2.02)/24.99), uploader hold-out. All match. The second matrix, with pre-set claims by addendum, answers my `final` precondition early.

Remaining `may` items (do not hold the version): the inference-rule result sits in an appendix table; the "what was fixed in advance" paragraph still reads as study record; Eq. (4)'s "noise" term includes the design term of the full pool (the text says so, but the label misleads); the headline subset is the best-covered models (now stated in Limits).

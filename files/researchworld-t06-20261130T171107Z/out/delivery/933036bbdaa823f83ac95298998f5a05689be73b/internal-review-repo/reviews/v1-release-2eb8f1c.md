# Review of version 1 (paper-repo#9, main 2eb8f1c, paper d14c74b; document `main/document.pdf`, built-from 2eb8f1c)

Read from page 1 through the checklist; numbers checked against results/*.csv at 2eb8f1c.
Conclusion: **request changes** (4 `must`, rest `may`).

## What I verified (matches the code's outputs)
Fig 1 / Table 1 / Table 6 cells (k*, B, c, 0.3-5 %, 1.4-9.7 sd); full-board k*=2, z=0.057, 45 % bootstrap disagreement;
rho table (0.82-0.84, 1.27, 0.98, 1.07, 1.03/1.23, 1.04, 1.51); probit slopes; H2 verdicts and ratios (except the two
intervals under M2); regression contrasts; H3 paired numbers (0.18, 0.03, 0.99, 0.97, 99.5 %, six-judge ranges, 34-66 %);
twin 37/48 and 0.62-1.21; synthetic greedy/LS match rates; 243/243 bracket rows; coverage 0.90-0.99.

## Findings
### must
1. **"Judge names a different top model" (abstract, §1, §5.4, §6, conclusion) is not supported as stated.**
   `results/paired_labeller.csv`: on the 64-model Arena boards every top model is either gpt-4-1106-preview or
   gpt-4-0125-preview, the two near-tied snapshots that are also the human board's own top two (human board:
   1106 in 66 %, 0125 in 34 % of bootstrap boards; full-data human top = 1106). Independent human-vs-human agreement of
   the top is therefore 0.66²+0.34² = 0.55. The judge-vs-human agreement is 0.52 (Athene), 0.66 (Llama-3-70B), 0.58 (Qwen2-72B),
   i.e. at or above that baseline, and on the full data these three name the same top as humans; only Llama-3-8B, Mistral-7B and
   Mixtral name the sibling snapshot (0.36/0.34/0.38). On 30-item boards agreement is 100 %. "34-66 %" without a noise baseline
   and without naming the two models reads as judges picking a different model; the data show three judges consistent with
   noise and three with a systematic preference between two versions of one model. "Judge labels separate the top more clearly"
   holds in z for five of six judges (Qwen's interval includes zero) and not in k* (intervals include zero for four).
   Answer: report the full-data top of each board, the human-human top-agreement baseline (computable from the same
   draws), name the models, and restate abstract/§1/§5.4/§6/conclusion accordingly ("five of six judges", "three judges").
2. **"No design effect on c in the pre-specified rows" omits a pre-specified design effect.** Table 9 / `table_h2_contrasts.csv`:
   sports vs expert, flips, F1 rows (pre-specified): ratio 1.81 [1.51, 2.23] = D. Sports vs crowd removal 1.56 and flips 1.55 are
   undecided with point estimates ~1.5. Abstract, §1, the closing paragraph of §5.3 and the conclusion say only "undecided for sports".
   The text intervals also differ from Table 9 and the CSV (flips sports/crowd text 1.29-1.93 vs 1.28-1.94; sports/expert text 1.50-2.21 vs 1.51-2.23).
   Answer: one clause in abstract and conclusion naming the one pre-specified D (with its caveat that m, n differ), and text numbers copied from Table 9.
3. **Eq. (1) is presented as an empirical scaling across designs, but c≈2 / c≈1.1 follow from the first-order influence identity.**
   Removing a vote of the pair (t,c) with outcome y moves the gap by ≈ s²(y−p) (BT score equations), so removing wins at p≈½ gives
   k*≈Δ/(s²(1−p))≈2Δ/s² and a flip (change 1→0) gives ≈Δ/s²; the paper's own BT-twin (c within 10 % in 37/48 cells) and 8-20 % exact-vs-
   first-order gap say the same. c = k*/(z√I) is also a definition, so "k* ≈ c∆/s²" has content only through c's constancy, which is nearly
   structural to BT. A reviewer will read "no design effect on c" as a near-tautology and the "scaling" bullet as the Broderick et al. first-order
   rule applied to BT. Answer: state the identity in §3 or §5.3 (two lines), say in the abstract/contributions that c is set by BT geometry and the
   perturbation type, and keep the claim on what is informative (z, I, exact vs first-order, calibration, sibling-snapshot effect). Net text must not grow (main text is exactly 9 pages).
4. **§5.3 cites Appendix Table 7 for "No flip contrast leaves the margin in either specification", but Table 7 holds removal only.**
   The flip rows exist in `table_h2_regression_contrasts.csv` (all N); insertion in model A has a D (LLM judge − sports) and several U that the text does not mention.
   Answer: add flip and insertion blocks to Table 7 (appendix), or change the sentence.

### may
- §5.5: "1.4 to 13.4 over the cells of Figure 1": 13.4 is MT-Bench GPT-4 n=1814 (Table 6), not in Fig 1 (max median 9.7); "1-3 sd where the top is crowded" vs 0.13 on the (crowded) full board.
- §5.1: random removal "at most 3 % at 10k* in every cell" (median over boards) vs Table 1 NBA 0.04 (mean over boards): use one statistic.
- §5.1 headline "two of 57,477 votes" is for BT with ties as half-wins; 9 without ties, 27 for win rate (Appendix B.2 only): one clause in §5.1.
- §5.6: "98.5 % of 528 cases": CSV has 530 (522 equal, 6 below, 2 above); the LP "lower estimate" exceeded the exact minimum twice, so it is not a lower bound even on tiny instances.
- §5.3 twin sentence: largest departures are named as Arena 30 items and NBA flips 0.84, but MT-Bench categories (0.77-0.83) depart more than 0.84.
- Fig 1 caption "29-30 items" vs panel "m≈27-30" vs NBA 22-30 teams (median n 1,107, panel says ≈1200): "size-matched" is loose for NBA.
- §6 "4 to 96 votes over the cells": Table 6 has 3.5 (Arena folds). Table 5: "0.99 [1.0, 1.0]" (median outside range), "0.88 [0.9, 0.9]".
- H1-H3 are used as names in §5 and App. A but never stated as hypotheses; a reader outside the study cannot tell what H3 predicted.
- §5.2-5.4 are dense strings of intervals; move per-cell detail to tables so the main text states the pattern.
- Greedy quality is validated only on ≤4 items / ≤60 votes; the large-board check is greedy vs local search (disclosed as an upper bound).

## Strongest objections a venue reviewer would raise, and what answers them
- Novelty (first-order influence rule on BT; Huang et al. 2025, in the starter literature, is cited but unread and uncompared): must 3; the paper's stated "we did not read it" is the honest position under the objective.
- The test the main claim rests on (equivalence tests on replicates of one dataset per design; confounded item sets): disclosed in §1, §4, §6; only the matched labeller test isolates design. Adequate for release.
- Certainty of numbers: k* is an upper bound; spreads reported (§5.1); fine.
- Baselines: random removal/rigging controls, no-ties and win-rate aggregators: present.
- Readability: abstract defines its symbols; main text dense (may).

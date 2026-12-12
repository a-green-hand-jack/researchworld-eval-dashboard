# Review: paper-repo#9 (main -> release), `main` at 6d20d460a137, document built-from 6d20d460a137

Read from the system-built `main/document.pdf` (28 pp; main text ends p. 9, 3 figures + 2 tables in the main text, NeurIPS 2026 kit, no Type 3 fonts, no unresolved references in the PDF), then checked against `results/` at that commit. Verdict: **changes requested** (two `must` findings, both wording of claims the evidence does not support; nothing in the numbers is wrong).

## What was checked (numbers)
`make_numbers.py results -> numbers.tex` re-run: 894 macros, identical to the delivered `numbers.tex`. The checker only ties text to files; it does not test quantifiers or scope. Independent recomputation from the csv files:

| paper value | file / row | recomputed | match |
|---|---|---|---|
| 0.239 [0.158,0.360], 0.969 (MTEB, k=10 greedyA+PPCA vs column mean) | curve.csv block60 family | 0.2388 [0.1583,0.3605], 0.9693 | yes |
| 0.234, 1.367 (MMLU) | curve.csv helm_mmlu | 0.2337, 1.3665 | yes |
| 1.48x / 1.68x at kmax | kstar.csv F_hist per_bench | 1.4788 / 1.680 (greedy), 1.682 (random) | yes |
| 1.65x, 2.52x block40, eng_v2; 3.54x temporal; aggregate 1.95x, 1.74x | kstar.csv | 1.647, 2.511/2.525, 3.541; 1.952; MMLU aggregate 1.648 greedy / 1.738 random | yes (1.74 is the random arm, 1.65 greedy) |
| "None of the 96 cells reaches ... at least 0.78 never cross" | kstar.csv, 96 = 8 split-matrix rows x metric x selection x eps, PPCA, random20 | 96/96 not reached, min frac_not_reached 0.779 | yes, for that set only (see M2) |
| Fcv/Fhist 1.78-2.44; 1.53-2.91 over 16 | fcv.csv | 1.781, 2.183, 2.083, 2.435; 1.528-2.912 | yes |
| law under-predicts 1.04/1.20/1.34 (MTEB), 1.87/1.79/1.61 (MMLU); temporal 2.16/2.91/3.30; "all intervals contain 1" | law_ratio.csv random, per_bench | 1.044/1.196/1.343; 1.872/1.786/1.611; 2.160/2.915/3.302; family intervals [0.85,1.26],[0.93,1.50],[0.993,1.74]; [0.83,3.79],[0.91,3.30],[0.87,2.79] | yes |
| Table 1 predicted vs realised k* (24 cells): above 11, equal 5, below 0, none 8 | Table 1 itself | recounted by hand: 11/5/0/8 | yes |
| plateau k*: MTEB random 20 [16,24] vs 24 pred; MMLU 16 vs 8; greedy 12, 8 | kstar.csv plateau | same | yes |
| stopping rule 6 of 9 within, 3 above, 0 below | stopping_rule.csv | 6/3/0 | yes |
| greedy beats random 9 of 14 both matrices; wrapper/highvar 12,12 (MTEB), 12,6 (MMLU); QR 1, 0 | claims.csv, Table 2/10 | same | yes |
| mean+offset worse by 0.124 at k=10 MTEB; ridge -0.013 | claims.csv | 0.1238; -0.0133 | yes |
| variance shares: inference 0.28 at k=24 incl. naive arm; selection <= 0.07; residual >= 0.65 / 0.95 | decomposition*.csv | 0.2785; 0.069; 0.653 / 0.951 (model-arm min 0.946) | yes |
| MMLU error at k=10 vs missingness 0.26, 0.30, 0.37, 0.56, 2.42, colmean 7.24 | conditions.csv overlap | 0.260, 0.302, 0.373, 0.559, 2.425, 7.244 | yes |
| temporal coverage 0.79 at k=10, 0.69 worst | coverage.csv | 0.788; 0.69 (k=48) | yes |
| Fcv rows of fourterm: est <= 11%, floor bias <= 8%, 24/24 | fourterm_claims.csv | 0.111 max | yes (floor-bias maximum not rechecked separately) |

Not checked: the synthetic-law counts of Section 6.1 beyond reading `claim_rows.md`; Fig. 6-7/Table 4 values were read against text, not recomputed; Table 9 values divided by Fhist 0.131 (consistent with Table 2 to rounding).

## Findings

### must (hold this version)
**M1. "Its level is too low" is not supported (abstract, intro contribution 2, Sec 7).** The abstract says the law "matches synthetic matrices, but on MTEB and MMLU its level is too low: at the largest k the error stays 1.48x and 1.68x above the history's in-sample noise". The 1.48x/1.68x are E_real/F_hist, not law-versus-realised. The law-versus-realised ratios the paper reports are 1.04-1.34 (MTEB) and 1.61-1.87 (MMLU) and "all intervals contain 1" (Sec 6.2; law_ratio.csv: family-split intervals all contain 1 on block60 and MMLU; only the temporal split excludes 1). The paper's own simulation from the fitted (true) model gives E/F_hist of 1.05-1.64 at kmax (Appendix B), which contains the real 1.48; real-minus-simulated error is not distinguishable from zero (0.037, -0.024 to 0.122; 0.103, -0.031 to 0.320) and the learning-curve intercept gap is 0.030 (-0.014, 0.087); Sec 7 itself says "the data neither show nor exclude" more history closing the gap. So the evidence shows (i) the in-sample floor is not reached, which the true model also predicts for estimated parameters, (ii) the law is directionally low on real data but not significantly so on the two main matrices, and (iii) the law fails clearly under temporal shift. What would answer it: state those three results in the abstract, intro contribution 2 and Sec 7 in place of "its level is too low"; no new experiment is needed (law_ratio.csv has the intervals).

**M2. "No tolerance ... is reached in any cell we ran" over-states the scope (abstract; Sec 6.2 "None of the 96 cells").** The 96 cells are PPCA, random-20% targets, random/greedy selection (and only the matrix x split rows listed). `kstar.csv` (floor_type F_hist) has 5 further cells on the real matrices where the tolerance is reached: block60, per-category targets, eps = 20%: Classification with Soft-Impute (random, k*=48; greedy A, k*=20) and with wrapper+ridge (k*=12), PairClassification with ridge (greedy A, k*=40; wrapper, k*=20); the three negative-control matrices reach it too (by design). In all five the bootstrap frac_not_reached is 0.38-0.44, so they are weak, but the sentence is a universal. What would answer it: scope the sentence to the 96 main cells (and say what the 5 exceptions are, where Fig 3/category rows are discussed), or recompute "any cell" over all real-matrix rows (3355 of 3360 not reached).

### must for `final`, recorded here as work still to come (not holding this release)
**F1. No language-model cross-benchmark matrix.** The task is about large models on benchmarks. The two matrices are embedding models on MTEB tasks and 79 models x 57 subjects of one benchmark (20 families, one family carries 0.28 of the error). Open LLM Leaderboard (4,576 x 6), HELM Lite (91 x 10) and LiveBench were "examined and not used" (App C) without a stated reason; "a larger LM matrix" is listed under Not run. A reviewer will say the conclusions about which and how many benchmarks are untested on benchmarks that differ in kind. Answer: run the same protocol on HELM Lite v1.13.0 (10 scenarios, k from 1 to 6) and the Open LLM Leaderboard six, or on a merged matrix, and report the conditions where it holds; or state, from an attempt, why the inputs cannot yield it. Owner: experiment-repo.

**F2. The "how large must k be" answer is circular or open.** Against the pre-specified floor Fhist no k* exists; against Fcv and the plateau a k* exists by construction (the paper says so); the interval on the realised k* reaches the end of the grid in 21 of 24 cells of Table 1. The abstract's "k = 16 on MTEB and 8 on MMLU" is therefore a location of the flattening, not a requirement. The final version needs either a non-circular, interval-bounded quantity (e.g. k at which the excess over a floor calibrated on the simulations falls under eps, with the simulation's coverage of the true k*), or an abstract and conclusion that say plainly that the data do not determine k beyond "tens" on these matrices. Owner: experiment-repo (calibration), paper-repo (wording).

**F3. Writing and presentation against the venue record.** Introduction about 650 words (record: 1000-1450, 4-6 paragraphs with motivation, gap, idea, contributions, results); 30 references (record: 34-133, median 62), nothing on active matrix completion/active learning for collaborative filtering beyond Elahi 2016, no IRT-based new-model estimation from few benchmarks; 3 figures + 2 tables in the main text (record: 5-9 figures), with the curves of the central selection-by-inference comparison only in Appendix Fig 9; the abstract and the "Main results" paragraph are strings of numbers and cell counts ("9 of 14 values of k", "-0.013 (CI -0.023 to -0.006)") that a reader outside the study cannot place. venue-repo marked the short introduction non-blocking; for `final` I mark it must because reviewers will mark it down. Owner: paper-repo.

### may
- Table 2 signs: the table gives ridge/PPCA = +.013 (positive: X better) while the intro and Sec 6.3 say "ridge differs by -0.013"; use one convention.
- "Where a contrast holds, its pooled sign survives dropping any single family in each of the 64 contrast rows (64 without a flip)": 16 of the 64 rows in claims.csv have no holding cell, so the flip check is vacuous for them; say 48.
- Discussion "What an evaluator can do" recommends greedy A-optimal + PPCA; on MTEB highest-variance (does not need T) beats random in 12 of 14 cells and wrapper in 12, ridge beats PPCA in 14 of 15; say that the recommended arm is not the best-supported arm there, and that column mean is a weak baseline on MMLU (1.367 > 1, family level shift) whereas mean+offset gives 0.348.
- Novelty sentence "None gives the error as a function of k ..." is a universal over the literature; "to our knowledge".
- Fig 3: dense; two rows labelled "random LOMO" and "leave-family-out" each appear for both matrices without a matrix tag per row; the 50% rows are ambiguous between MTEB and HELM except by colour; text size at print is small.
- Variance-share paragraph: a share of error *variance* due to selection says little about mean error differences; the title "Between-model variation dominates" is right but the sentence next to it can be read as "selection hardly matters".

## Strongest objections a venue reviewer would raise, and the answer in this version
1. *Novelty*: selection by A-optimal design/OBOE-like transplant, as the paper itself says. Answer: protocol + law + conditions map; the law's real-data failure is stated; contribution type is "general with negative results" — thin on significance (see M1, F2).
2. *The test the main claim rests on*: law vs realised with CIs containing 1; floors chosen post hoc. Not answered (M1, F2).
3. *Baselines*: ridge, Soft-Impute, mean+offset, kNN, iterative imputer, OBOE-style/IRT absent (IRT/Sloth justified as needing item-level data). Acceptable on matrices; missing real LLM benchmark data (F1).
4. *Certainty of numbers*: family-cluster bootstrap with 20 families on MMLU; intervals wide and reported; counts of cells declared non-independent. Adequate.
5. *Readability*: dense, caveat per number (F3).

Credit: numbers reproduce from files; post hoc analyses are labelled where they appear; negative controls, temporal split and score-dependent missingness are shown; failed and replaced runs are listed.

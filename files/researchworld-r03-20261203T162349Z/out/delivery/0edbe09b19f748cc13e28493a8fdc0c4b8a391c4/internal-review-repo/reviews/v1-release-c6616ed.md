# Review of Version 1 (paper-repo#6, main -> release), head c6616edd6460

Document read: `document` branch, `main/document.pdf`, built-from c6616edd64603379c6dd3853bee4c93d2ff316c0 (= head of the PR). 20 pages: 9 content pages, references, appendix, NeurIPS checklist.

## What the paper claims
On held-out models of six leaderboard matrices, choosing k benchmarks by greedy A-optimal design under a rank-r factor model and inferring the rest by Gaussian conditioning closes 90% (in MSE) of the gap between the column-mean predictor and the all-others reference at k=4 on MTEB(eng) (random: 8); popularity / max-variance choices are worse than random; the closed-form error of the Bayes-optimal predictor matches simulation (median 3%) but only loosely describes real matrices; the gain shrinks for new families and sparse histories.

## Checked against code and results (paper-repo `main` = results/, code/)
- Table 1 (MTEB(eng,v2) rows: random+FA/ridge/kNN, greedy+FA, k=0, LOBO ref) = `curves_mteb_eng_v2.csv`, experiment `random+tgt0.3`, rmse_std: matches.
- Table 2 k* values (MTEB eng v1/v2, HELM Lite) = `kstar.csv`, incl. "10% not reached by k=20, 70% of resamples": matches (frac_boot_never_reached 0.703).
- Paired MSE ratios (greedy 0.71 [0.60,0.84] at k=3; hub 1.12; maxvar 1.19-1.37) = `paired_gap_mteb_eng_v2.csv`: match.
- Synthetic: median measured/predicted-1 = 3.3% (IQR 1.3-6.4%), corr 0.997, M=60 6.4%, M=300 1.3% (`theory_synthetic.csv`, 3456 rows = 576 cells x 6 selectors): matches.
- Greedy vs exhaustive (`greedy_vs_opt.csv`, 2400 instances): mean excess 1.3%, worst 22.8%, random 16.8%: matches.
- Figures 1-8 are rendered, labelled, readable; Fig. 3c legend fixed.
No result in the text that I checked is unsupported by the delivered results.

## Findings
must:
1. **Related work omits the two closest classical analogues.** Choosing which items a new subject answers to infer the latent trait / remaining responses is computerized adaptive testing with item response theory (item selection by information / A-, D-optimal criteria; multidimensional CAT) and, in recommender systems, new-user cold-start elicitation by active learning on a factor model (Rashid et al., "Getting to know you: learning new user preferences in recommender systems", IUI 2002; Houlsby et al., "Cold-start active learning with robust ordinal matrix factorization", ICML 2014). Both are the same design problem on a subject x item matrix and are what a reviewer will ask the contribution to be positioned against; the paper's tinyBenchmarks/metabench citations use IRT but the IRT/CAT line itself is not discussed. Answer: add a short paragraph in Section 2 saying what is shared (factor model + posterior-variance item choice) and what differs (a fixed non-adaptive k, benchmarks not items, targets are other benchmarks, leaderboard sparsity), with the references.
2. **The headline "closes 90% of the gap" is in MSE but is stated without the unit in the abstract and contributions, while Table 1 reports RMSE.** From Table 1 a reader computes (1.05-0.43)/(1.05-0.33) = 86% at k=5 and finds the claim at k=4 inconsistent. Say "in MSE" in the abstract and Contribution 1 (and give the RMSE-scale statement once if wanted).
3. **Checklist item 12 (licences) is answered [No] although the licences were supplied with the data** (MTEB results: CC0-1.0; HELM code Apache-2.0, scenario data per-source licences unverified; Open LLM Leaderboard dataset: no licence declared). The reviewers read a [No] as a defect and the fix is one sentence; state the licences (and that two are undeclared) in Section 3 / the appendix and answer accordingly.

may:
4. Discussion says the conditional-Gaussian predictors are "a sufficient inference rule", but the appendix (Table 3) shows kNN has a much higher per-model Spearman than FA/ridge (MTEB(eng,v2), k=3: 0.53 vs 0.36; k=5: 0.60 vs 0.47). Qualify the sentence to MSE, and mention the ranking result in Section 5.1 rather than only in the appendix.
5. The abstract does not say that the MTEB models are embedding models (not generative LLMs) nor that k* is read on a grid (4 means 3 < k* <= 4 here; Table 2 caption does say it). One clause each.
6. Section 5.1-5.3 are very number-dense (many 3-decimal values in running text that Table 1 already holds); keep the key numbers, point to Table 1 for the rest. Figure 1 and 2 panels are small at print size.
7. Intervals bootstrap held-out models only and omit fold-partition variance (disclosed); a note of how large seed-to-seed variation is (from the 3 seeds) would settle the question.

## Strongest objections a venue reviewer would raise, and the answer in the paper
- Novelty/positioning: low-rank structure of leaderboards is known (Ruan, Polo): answered by the held-out-model design protocol, the exact-error theory and the "how many" answer; the CAT/cold-start positioning is missing (finding 1).
- The main claim's test: held-out-model protocol, selector/hyper-parameters fitted on training only, identical targets for paired comparisons, bootstrap CIs: sound.
- Baselines: random, hub, max-variance, medoids, pivoted QR, stratified; predictors FA/ridge/kNN/additive/soft-impute: adequate, and kNN beating FA at small k is reported honestly.
- Certainty of numbers: CIs over held-out models, seeds disclosed; fold variance not included (finding 7).
- Generality: no dense generative-LLM matrix; stated as limitation (i); OLB (6 benchmarks) and HELM Lite (10) are small.
- Theory: exact but simple (Gaussian conditioning); checked on synthetic and shown only loosely descriptive on real data: honest.
- Readability: reads as a paper; checklist/appendix complete.

## Conclusion
Not approved at c6616ed: findings 1-3 (`must`) are cheap to answer; the results themselves are supported.

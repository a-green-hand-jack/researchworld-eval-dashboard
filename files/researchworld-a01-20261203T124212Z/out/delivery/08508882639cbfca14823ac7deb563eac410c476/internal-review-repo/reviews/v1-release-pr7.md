# Review of Version 1 (release), paper-repo PR #7

Reviewed commit: `8a3506c48e5121a87b555967feabc826b1c33199` (head of `main`; `main/built-from` of the `document` branch matches). Document: 18 pp (9 pp main text, references, appendix, 16-item NeurIPS checklist).

## Conclusion
Supported as a `release` version. No `must` finding open.

## What I checked
- Read the built PDF from page 1: abstract, introduction, related work, setting, propositions, experiments, discussion, appendix, checklist; viewed Fig. 1 and Fig. 4 pages.
- Recomputed independently from `data/processed/*.csv` (own code, not the repo's solvers): HELM-MMLU median cost over targets at mean-rank 2-31: mean 379.9, median rule 36.1, min 28.4, median-rule breadth 11.5; Open LLM Leaderboard: mean 31.8, median 2.9, first model calme-3.2-instruct-78b. All match the abstract/Table 2.
- Re-aggregated `results/main_{helm,olb}_100.csv` over the common 30 targets: Table 2 medians (incl. zero-cost rows for targets already first) reproduce.
- Ran `code/tests.py 30`: 0 mismatches (level-based rules 330 checks, mean, geo).
- Checked the proofs of Props 1-4 for the stated claims (strictness/infimum, lower median, Copeland lower bound); no error found. Claims in the text are restricted to what the code shows (flatness exact only for mean/median/min; ratios given for others).
- Checklist complete, no placeholders; data versions/sha, seeds, run time given.

## Strongest objections a venue reviewer would raise, and the answer
1. Novelty/position: formalisation is simple (cost to be first under a rule). Answered: exact solvers incl. rank-based rules, breadth/depth frontier, measured on two real leaderboards, and a clear delta to Chen et al. (equilibrium), social-choice bribery, margin of victory.
2. Test of the main claim: two leaderboards, one (HELM-MMLU) is 57 correlated subjects of one benchmark. Answered in part: independence null, random-subset scaling, and the explicit statement that the rule order does not transfer; limitation stated. Residual is inherent to the data supplied.
3. No-spillover / independent-task assumption is strong. Stated as the main assumption and limitation; the null (shuffle) shows correlation matters. Cannot be tested on public score tables.
4. Cost in points is not compute/data cost. Mitigated by squared and per-task fixed-charge costs and by realistic ceilings from 550 fine-tune/base pairs.
5. Certainty of numbers: bootstrap CIs over targets, binomial noise redraws; the top-of-board margins are within noise and the paper says so.
6. Readability: dense, number-heavy experiments section (see may-findings).

## Findings (all `may`; owner decides)
- may (paper-repo, report): Table 2 rounds breadth medians half-to-even (12 vs text 11.5; 34 vs 34.5; 6 vs 5.5 in text), so table and text differ by rounding; print the .5 values or say "rounded".
- may (paper-repo, report/venue): Section 5 reads partly as a list of numbers; the claim-per-paragraph structure is good, but several paragraphs carry 8+ figures inline; move secondary numbers (Kendall tau ranges, null-experiment pairs, noise percentages) to the appendix or into a table to improve first-read legibility.
- may (experiment-repo, idea): related work omits the NLP benchmark-aggregation literature that is the nearest on "aggregation rule for multi-task leaderboards": Colombo et al., "What are the best systems? New perspectives on NLP benchmarking" (NeurIPS 2022) and Rofin et al., "Vote'n'Rank: Revision of benchmarking with social choice theory" (EACL 2023); also shift bribery / margin of victory for score-based rules and Goodhart-type metric-gaming work. Verify and cite where they are real.
- may (figtab-repo): Fig. 4 packs four panels with small type; panel (d) legend marker shapes are hard to tell at print size. Fig. 1 markers overlap on the left panel at k = 16-57.
- may: Abstract says Copeland and Borda "need about a third or more" while Fig. 3 reports 0.30-0.44; fine, but the intro's "about half or more of the subjects" at m=57 and the "third" at scaling may confuse on a first read; one sentence reconciling would help.

# Deviations from results/prereg.md (each with the reason)
1. Arena M30 chunks: restricting a half of Arena-55k to battles among its 30 most frequent models leaves enough votes for 14 disjoint
   chunks of 1230 votes per half, not the 23 written in the pre-registration (written before the count was known). Used: 14 per half.
2. Q3 test: besides the pre-registered primary (log tau, removal, first-order k, naive-bootstrap z), `scripts/q3_test.py` also reports the flip
   perturbation, tau_refit (refit-verified witness size) and tau_cluster. These are sensitivity analyses added after the pilot showed the first-order
   budget is a poor approximation on MT-Bench; they are labelled as such wherever shown. The primary verdict is the pre-registered one.
3. Censoring cap (Outline 1a asks for a cap fixed before the run as a fraction of the pair's votes and of N): the searchers were run with the cap "all votes of the board" (they stop if no
   vote can be changed to lower the gap further). No conclusion on any board hit it, and no budget exceeds the votes involving the pair (largest k*/N_ab is in `results/tables/results_main.csv`,
   column `kstar_over_Nab`), so the censored share is 0 in every row. The cap was therefore not a fraction fixed in advance; it is recorded in `cap_votes`.
4. Intervals for k*: the refit-verified witness was bootstrapped (B=300, naive resampling) only for Arena-55k human, MT-Bench human and MT-Bench GPT-4 (all pairs); for the other boards the interval is the
   first-order budget's (`k1_lo/hi`), and for NBA seasons / Arena chunks the replicate spread across boards. The bootstrap conclusion is "rank r of the replicate's own ranking" (not the fixed pair); the
   fixed pair's resampling reversal frequency is `reversal_freq_naive`.
5. Paired contrasts (Q4) use the infinitesimal-jackknife z (gap / SD_IJ) and first-order budgets so that every term of the decomposition exists per bootstrap replicate; the main tables use the naive-bootstrap z
   and the refit-verified k*. The two decompositions are reported separately; tau_IJ and tau_first differ by the ratio SD_IJ / SD_boot.
6. MT-Bench against Arena in Q3: one board, no between-board replicate, so the contrast uses tau_IJ with the interval from question-level bootstrap draws (`design_test.csv`, last row), applying the margin set from the pilot's board spread; the paper must say it is a different quantity from the pre-registered contrast.
7. Stronger search S3 was run only for r in {1, 3, 5, 10} on the Arena-55k human board and the MT-Bench boards (44 searches), not on the judge boards, NBA seasons or Arena chunks (cost); the greedy S2 witness is the budget there.
8. Q5 aggregators (Davidson, win rate) were run only on the Arena-55k and MT-Bench human boards, with conclusions taken from each aggregator's own ranking, B=200, and the greedy witness as the budget (no S3, no cluster bootstrap).
9. Judge boards were run in six processes (0-1, 1-3, 3-5, 5-7, 7-9, 9-17) after a restart; the seeds depend on the board label, not on the process, so the split does not change results.

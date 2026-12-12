# Locked real-panel audit: fidelity, certification and cost

**Scope and provenance.** Same pinned CPU Qwen/MMLU-Pro panel, n=128, K=32, N=2,048, M=1,920, all 32,768 T/order trials. Select once on T; one coupled fresh-audit path per trial supplies all seven budgets m=128/256/480/960/1440/1680/1800. Within-budget real comparisons pair on the same winner, exact incumbent V cache, and trial. The three SRS reports share one sample; restricting the same uniform permutation to incumbent-correct/incorrect strata couples proportional preallocation to SRS without changing either sampling law. Allocation is nearest-even to proportional with caps and a positive sample in both nonempty strata. Only audit sample winner outcomes enter the reports; exact V truth is attached separately. Source: `replay.search_block`, `observe_audits`, `audit_frame`; `audit.allocation`, `sample_paths`, `hg_table`, `strata`, `fresh_reports`; `summarize.evaluate_audit`, `audit_summary`. Real runs are `job-8a9457e38c` (replay, 293.1 s app elapsed) and `job-4bb2e63457` (corrected summary of the same cases), followed by a local regeneration adding the margin-conditioned paired contrasts from those cases. `diagnostics/attempts.md` explains the summary-only correction; final numbers verify directly against raw endpoints/counts. Real target is finite V, not out-of-domain performance. MC uncertainty is over paired trial/audit paths on that one panel, not across different models or datasets.

## Point precision and interval validity differ

Mean bias/RMSE/width apply to the score or, after subtracting the same exact incumbent V score, gain. Coverage uses winner's exact V accuracy, equivalently exact gain under that translation. Interval endpoint and MC uncertainty are distinct.

| Report | New winner calls | Point RMSE (pp) | Covered / 32,768 | Mean interval width (pp) |
|---|---:|---:|---:|---:|
| Naive reuse (unadjusted binomial interval) | 0 | 5.305 | 28,699 | 16.519 |
| Fixed-library simultaneous projection | 0 | — | 32,599 | 26.724 |
| Direct SRS | 128 | 3.798 | 31,453 | 15.339 |
| Paired SRS | 128 | 2.907 | 32,746 | 19.171 |
| Poststratified SRS | 128 | 2.707 | 32,752 | 17.894 |
| Preallocated | 128 | 2.683 | 32,754 | 17.823 |

Naive reuse had +3.758 pp bias in this cached comparison and undercovered (87.58%). Projection covered 99.48% over tuning splits but returned no corrected point and much wider intervals; its guarantee is not conditional on the selected winner and split. Direct SRS at m=128 reduced RMSE versus reuse by 1.507 pp (paired 95% MC [1.461,1.553] reduction) while increasing coverage by 8.405 pp [7.990,8.819] and narrowing by 1.181 pp [1.171,1.190]. Preallocation versus direct at m=128 reduced RMSE by 1.115 pp [1.088,1.142], but widened intervals by 2.484 pp [2.465,2.503]. With the same interval construction, preallocation changed RMSE versus poststratified SRS by just −0.0240 pp [−0.0323,−0.0158], with width −0.0714 pp [−0.0778,−0.0650]. At m=1,440 the corresponding RMSE difference versus poststratification was −0.00029 pp [−0.00123,+0.00066] (unresolved, not equivalence). Relative to the paired SRS report with conservative win/loss bounds, allocation lowered RMSE and width at both representative budgets. The direct report's lower coverage than the incumbent-informed intervals in these replays is a conservatism difference, not a failure of nominal direct-SRS calibration.

## Certifying a useful gain is harder than reporting it accurately

Strict interval policy: certify if lower > tau, rule out if upper ≤ tau, else abstain. In this real replay, at tau=0 there were 26,273 true gains and 6,495 non-improvements; at tau=2 pp there were 892 and 31,876. Each truth class pertains to the full V. Treat abstention separately from wrong point promotion, and distinguish the false-certification rate among truth negatives from the false fraction among certificates.

| tau | m | Method | True certificates | False certificates | Rule-outs (pooled) | Abstentions (pooled) |
|---|---:|---|---:|---:|---:|---:|
| 0 | 0 | Cached naive reuse | 4,301 | 947 | 7 | 27,513 |
| 0 | 0 | Projected | 271 | 48 | 0 | 32,449 |
| 0 | 128 | Direct SRS | 1,116 | 116 | 447 | 31,089 |
| 0 | 128 | Preallocated | 43 | 1 | 2 | 32,722 |
| 0 | 1,440 | Direct SRS | 12,177 | 58 | 641 | 19,892 |
| 0 | 1,440 | Preallocated | 10,047 | 0 | 135 | 22,586 |
| 0 | 1,800 | Direct SRS | 20,298 | 19 | 1,748 | 10,703 |
| 0 | 1,800 | Preallocated | 19,192 | 0 | 1,077 | 12,499 |
| 2 pp | 1,440 | Direct SRS | 29 | 67 | 16,406 | 16,266 |
| 2 pp | 1,440 | Preallocated | 1 | 1 | 14,158 | 18,608 |

At zero, direct SRS vs preallocation certified 4.25% vs 0.16% of genuine improvements at m=128 (pooled abstention 94.88% vs 99.86%), 46.35% vs 38.24% at m=1,440 (pooled abstention 60.71% vs 68.93%), and 77.26% vs 73.05% at m=1,800. At m=1,440, paired preallocation-minus-direct differences at zero: true certification −8.11 pp [−8.59,−7.63] within improvements; false certification −0.893 pp [−1.192,−0.584] within non-improvements; pooled abstention +8.22 pp [7.81,8.63]. At the same budget allocation vs same-construction SRS poststratification changed true certification by +0.008 pp [−0.199,+0.214]; vs paired win/loss-bound SRS the increase was +2.779 pp [2.474,3.083]. These are different full protocols and can have different actual false-certification probabilities despite equal nominal coverage; do not attribute the substantial direct-vs-preallocated gaps to allocation alone. A zero observed false certificate count is not zero risk.

The average ordering is not universal. At tau=0 and m=1,440, among the 25,381 gains in (0,2] pp, preallocation vs direct reduced certification by 8.53 pp [−9.02,−8.03]. In the (2,5] pp bin (892 cases, actual maximum gain only 2.40 pp), it increased certification by 3.81 pp [2.13,5.50] (872 vs 838 certificates, with 47 allocated-only and 13 direct-only). This is a realized margin subgroup comparison, not uniform power; at the two largest m the observed promotion in that bin was 892/892 for both. At tau=2 pp, even m=1,800 certified only 56/892 (direct) vs 5/892 (preallocated) genuine gains; they were at most 0.40 pp above threshold. Do not substitute the hypothetical +2 pp **above threshold** design curves for these small realized margins. False fraction among certificates can be large even when the individual null rate is small: e.g. direct at tau=2 pp, m=1,440 had 67/96 false among certified but only 67/31,876 among true negatives. These are replay frequencies, not guarantees for choosing future prompts. Sparse paired differences use the stated conservative discordance guard.

## Achieved Monte Carlo precision

Across fresh real methods and budgets, pooled interval-policy rates have Wilson half-width at most 0.542 pp, meeting the predeclared 1 pp target; pooled paired policy differences versus direct SRS have half-width at most 0.484 pp. For false certification in the realized near-null bin (−2,0] pp relative to the threshold, the widest half-width across the fresh methods is 0.324 pp, within the 0.5 pp target. These half-widths are half the interval length, not symmetric errors around the point. The smaller positive class at tau=2 pp (n=892) does not support all contrasts equally well: e.g. at m=1,800 the paired-SRS minus direct difference in abstention for this class has half-width 2.44 pp (misses the 2 pp target), and direct true certification at this budget is 56/892 (6.28%, Wilson MC [4.87,8.07]). This sampling uncertainty is separate from the small margins and limited ability of either audit to certify them.

## Budget and reproducibility

The observed incumbent-correct counts in V ranged from 477 to 515 of 1,920 (mean 496.91). At m=128, preallocation prescribed and achieved 32–34 incumbent-correct items (mean 33.09), versus realized SRS counts 13–57 (mean 33.19); at m=1,440 the corresponding ranges were 358–386 and 337–408 (means 372.68 and 372.72). The other stratum gets the remainder in each path. All 32,768 paths at each of the seven budgets were executed, with no resampling or padding.

All fresh designs use m new winner queries per standalone cached report; an absent incumbent cache costs 1,920 evaluations of b on V if built fully, and a cold paired SRS gain report costs 2m queries. The evaluated paired-SRS intervals use the known incumbent count to cap their win/loss upper bounds; a truly cold paired report cannot use that cap and need not have the same interval width or decisions. Search costs 4,096 challenger queries (+128 for incumbent on T if needed), separately. A report is one budget for one locked winner, not a sum of ladder budgets. Actual research used 67,584 inference choices to obtain the full reference panel, not new inference on every replay. `results/runtime_ledger.json` details total CPU and retained storage. `results/real_audit.parquet` (229,376 trial × m rows) and `results/summary/{audit_fidelity,audit_decisions,audit_paired_vs_direct,audit_paired_allocation_ablation,audit_paired_vs_zero_calls,real_audit_margin_pairs,real_audit_allocations,real_call_cost}.csv` carry complete supporting numbers (filter dataset=real). All fixed-count scenario cases, exact power and controlled empirical checks are separately preserved; do not treat that validation or design power as benchmark observations.

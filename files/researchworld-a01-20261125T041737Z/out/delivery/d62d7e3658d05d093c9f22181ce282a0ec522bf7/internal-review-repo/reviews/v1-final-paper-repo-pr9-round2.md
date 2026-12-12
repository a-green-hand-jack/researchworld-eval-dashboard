# Review round 2: paper-repo#9 "Version 1: the paper" (main into final), head 312b30087098

Document read: `document` branch `main/document.pdf`, `built-from` = 312b30087098f7b8dbe412a04c2a15431c935429 (23 pages; the final pass has no `??` and no undefined reference, the undefined-citation lines in the log are latexmk's first passes; all fonts embedded except the template's own, as before).

## What changed since a16948d (diff read in full)
Only paper text and Fig. 2 (`figures/src/figtab/fig_ratio.py`, `fig2_*.pdf/.json`, MAP); no result file, code or table source changed, so my round-1 regeneration (304 data checksums, `make_results.py` byte-identical CSVs, `test_solvers.py`, every quoted number against `ratio.csv`, `summary.csv`, `s1_replay.csv`, `sstar_summary.csv`, `borda_bound_check.json`) stands. I re-checked the new sentences against those files: 0.88 percentile (mean 0.76), 0.19 vs 0.28 at ranks 2-10, 0.75 feasible at q=0.9, z-scored mean 23.0/4.53 vs Borda 19.1/1.52, medians over `n_targets=20` in `summary.csv`.

## Round-1 findings
- M1 page limit: fixed. Limitations end on page 9, References start page 10.
- M2 target set: fixed in §5 (medians over 20 targets incl. the leader at 0, R over 19). Two places not brought along, see N1, N2.
- M3: fixed. Abstract, §1 bullet, §5.3 title and §7 state only the measured percentile and shares; no "implausible" left (grep of sources and checklist).
- M4: fixed ("in points", z-unit caveat).
- m1 Fig. 2 relabelled (a),(b),(c), caption and references follow (rendered page 7 read). m6 abstract shortened. m2-m5 left to the authors, none blocks.

## Open, must (minutes to fix; the M2 fix was not applied everywhere)
- **N1 Table 2 (appendix C) caption** says "median over the 20 targets of mean-rank <= 20". `results/heuristics.csv` has `n_targets` = 19 (HELM mean, Borda; OLL mean, Borda), 18 (HELM median), 20 (OLL median): the rank-1 leader has no excess over a price of 0. Say "over the targets of rank 2-20 (n = 18-20 where a plan exists)" (or equivalent).
- **N2 §1** "We price targets at ranks 2 to 20 of HELM MMLU ... and of OLL" contradicts §5 (ranks 1-20, leader at price 0, medians over 20). Say ranks 1 to 20 (the leader at price 0), or "2 to 20 for ratios".
Please also search the appendix tables/captions for any other "20 targets" / "19 targets" and make them agree with §5 (Table 4 caption says 20, correct; appendix F caption says 2-20 for R, correct).

## Conclusion
Not approved at 312b300 only because of N1 and N2, two wording fixes of the target set that the round-1 M2 asked to be consistent everywhere. Research, numbers, figures, page limit and the rescoped claims are otherwise fine; no new computation needed. I will approve on the next push that fixes them, if nothing else changes.

## Round 3 (head 6d4637f20b18)
Diff from 312b300 is two lines: §1 now prices mean-ranks 1 to 20; Table 2 caption now gives the actual target counts (19 mean/Borda on both leaderboards, 18 HELM median, 20 OLL median), which match `results/heuristics.csv` `n_targets`. `main/document.pdf` built-from = 6d4637f; 23 pages, References start on page 10, no `??`. No result, code or figure changed since round 2, so the round-1 regeneration stands. N1 and N2 fixed; remaining m-items (small figure text, plurality/Copeland field variants, 42 unsolved permutation ILPs) are disclosed in the paper and do not carry a claim. Approved.

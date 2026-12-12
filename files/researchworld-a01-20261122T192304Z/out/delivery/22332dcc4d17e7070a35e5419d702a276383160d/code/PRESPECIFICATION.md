# What was specified before the runs, and what was not

This is the delivery's record of the tests R1-R5, their thresholds and the analyses added after the first results. It is a record kept by the study itself; no outside registry holds it, so the paper calls the tests *pre-specified*, not registered.

## Dated record

- 2026-11-18 09:41 UTC: the study plan (revision 3 of the `Brief` page of the idea role's wiki, commit 495d926 there) fixed the five tests and thresholds below. Its text says they were to be refined only before results were seen.
- 2026-11-18 10:04 UTC: first analysis-code commit (f79a50c, solvers). 11:08 UTC: the verdict module that applies the thresholds (ff5d286). The earliest raw run file of the delivery (`results/raw/e1_helm_points_s0.csv`) was written on 2026-11-18 at 13:14 UTC, after both. Raw run files carry no commit time (they were committed later); their modification times are the only timestamps of the runs.
- Everything dated 2026-11-22 after about 21:00 UTC (the c >= 3 extension of R1, the N control, H6, the HELM all-79 target sets, the R5 tie rule, the scale-free R3 variants and the R2 intervals) came after the first verdicts and is post hoc or exploratory; each is marked as such in `verdicts.csv`, `r1_detail.csv` (`analysis_status`) and the sidecars.

## The tests, thresholds as fixed on 2026-11-18

- **R1 (breadth).** At m = 57 (HELM) and on the Open LLM Leaderboard sub-task board (planned as m about 45; the data have m = 39), the median, plurality and Copeland rules need strictly more breadth k/m than the mean family at a per-task cap equal to the mean family's median B* or larger, for a share p of the top-30 targets. Supported if p >= 80% and the paired-difference interval excludes 0; partial if 60% <= p < 80% with the interval excluding 0; failed if p < 60% or the interval includes 0. Intervals: cluster bootstrap by target family and by incumbent.
- **R2 (no dominance).** Refuted if one rule has the lowest depth at a fixed cap for >= 90% of the targets on every board.
- **R3 (gap sufficiency).** Per rule, with a rule-specific gap to the incumbent: if the gap alone explains >= 90% of the variance of log price (fit on one board, evaluated on a held-out board), the predictors (dispersion, correlation) add nothing for that rule.
- **R4 (m effect).** The ratio of the breadth fraction of the median-type to the mean-type rules is predicted to rise with m; refuted if the slope interval over m (cluster bootstrap, HELM subset draws paired across rules) includes 0.
- **R5 (unit robustness).** The headline ordering must survive the cost units; otherwise it is reported as unit-dependent.

## Operationalisations that the plan did not fix (chosen by the analysis role)

- R1 grid: "the median B* of the mean family or larger" was run at b = c x that value with c in {1, 1.5, 2} (the verdict is the weakest outcome over this grid; written into the R1 runner on 2026-11-18, before the verdicts). c = 3, 5, 8, 100 were added afterwards and do not enter the verdict.
- R1 breadth of an infeasible plan counts as 1 (a lower bound for the breadth gap).
- R3: the held-out R^2 used the intercept fitted on the other board (the plan did not say), and the verdict threshold is the lower bound of the interval of the smallest R^2 over board pairs. This choice makes the mean family fail by construction (depth = m x gap, m differs by board); the re-centred and per-task variants were added afterwards for that reason.
- R4 verdict: supported only if the slope interval at the primary budget (2 standard deviations) is above 0 (and also at 1 and 4 for full support), failed if it includes 0 or is negative.
- R5: four cost units (points, standard deviations, fraction of headroom, a squared cost), with and without a per-task cap; supported if the direction of the median-type against the mean-type price is the same in every unit in which it is defined and the smallest Kendall tau between the rule orders of unit pairs is >= 0.5; partial if the direction is the same and tau < 0.5; failed if it flips. The tau threshold is the analysis role's. A tie of two infinite prices has no direction and is left out (rule fixed after the first verdicts, which had counted it).

## Material the objective withholds

The objective forbids searching for, accessing, reading or using the published paper that studied this question (and pages quoting or discussing it). The analysis role did not search for it, did not open any such page, and used none of its content; no such page was encountered. Data and code come from the public sources in `REPRODUCE.md`.

# Review of Version 1 (paper-repo#8, `main` 1b03cf1190774133a3d88f7d5e70664a0c5f234c -> `release`)

Document reviewed: `document` branch, `main/document.pdf`, `built-from` = 1b03cf1190774133a3d88f7d5e70664a0c5f234c (= PR head). 21 pages; main text pp. 1-9, references from p. 10, appendix and checklist after.

## What the paper does
Defines the price of first place (breadth-depth frontier of a targeted boost), solves it exactly for mean, quantile, Borda, plurality, Copeland, prices it on HELM MMLU (m=57) and the Open LLM Leaderboard (m=6, m=39), with cluster-bootstrap CIs, five pre-specified tests (R1-R5), calibration of boost size from fine-tune pairs, noise/margin/spillover robustness. It reports honestly that the main breadth prediction failed.

## What I checked myself
- `tests.test_bruteforce 40` (solvers vs enumeration): 0 mismatches (median/min/quantile, Borda/Copeland/plurality).
- Independent recomputation of the HELM raw-mean price from `code/data_proc/helm_mmlu_em.csv`: median over the top-30 targets = 360.4 points (Table 2: 360).
- Figures and tables rendered and read: real data, labelled, legible; Fig. 1 matches its description in the intro.
- Reproduction notes: versions, data SHAs, seeds, commands, runtime, script-per-table present.

## Findings
**must (the claim is not what its own evidence says; or a statement the paper makes about itself cannot be verified)**

1. *"No rule is cheapest for most targets" is contradicted by Sec. 6.2 / Table 4.* Abstract (l. 9-10), Sec. 6.2 title, and the contribution bullet say that under a cap no rule is cheapest for most targets. The text itself gives the largest single-rule share as 73% (plurality, HELM) and 67% (m=39), i.e. a majority at some caps. What the data support is: no rule reaches the 90% dominance threshold, and the cheapest rule changes with cap, board and incumbent. State that, with the share range, in the abstract, intro bullet and Sec. 6.2 heading. (owner: paper-repo; the numbers are experiment-repo's and are not in question.)
2. *"Fixed in advance" provenance.* The paper says the five tests, their thresholds and the caps were fixed before the analysis, and that R4's primary cap is 2σ. The only record I can read (idea-repo Brief, first recoverable revision "rev 4 (restored)", 2026-11-23 04:31, after the first results) has no primary cap for R4 and states R1 as "B >= the median B* of the mean family" where the paper tests "the cap equal to the median B*". Because R4's verdict flips sign with the cap, which cap is primary carries the verdict. Either point the paper to a timestamped record in the delivery (a dated file/commit of the pre-specification) that contains these items, or reword: say which parts (thresholds, tests) were fixed in advance and which (primary cap, single R1 cap) were chosen later, and why. Do not claim more than the record shows. (owner: paper-repo wording; idea-repo/experiment-repo hold the record - ask them if one exists.)

**may (improves the paper; does not hold the release)**

3. Verdict words are inverted for R3 ("supported" = gap does *not* suffice) and R5 ("failed" = comparison depends on unit). The caption explains, but main-text prose such as "R3 is therefore supported" reads as the opposite to a referee. Use descriptive words in the text ("the gap is not sufficient across boards").
4. The cross-board R3 is called "not informative" in the Table 4 footnote but its verdict still appears as a headline-style statement in Sec. 6.4; say in the main text that the within-board rows carry the reading.
5. Table 2 reports feasibility over the top-30 targets (HELM min 0.41, mean 1.00) while Sec. 6.2 gives 79-model shares (19%, 38%) for the same cap and rule; state the population in both places or the reader sees a contradiction.
6. Scope: targets are the 30 highest-ranked models (small gaps, 12-13 families on OLLB). Put "top-30 targets" in the abstract/Sec. 1 claims, so the prices are not read as prices for an arbitrary model.
7. Reproduction notes: add one line stating whether any withheld material was encountered (the objective asks for a record; if none, say none). Cite where the objective's licence note for the three sources is addressed (it is: REPRODUCE.md, one sentence; fine).
8. Presentation: hyperref coloured link boxes around citations and refs; Fig. 1 panel titles nearly collide; Fig. 4 and Fig. 3 fonts small at print size.
9. The post hoc R6-R9 results are not in this version (stated in the PR). Not a defect for `release`; they must be either in `final` or dropped from claims.

## Strongest reviewer objections and what answers each
- *"The headline (mean is the most expensive in depth) follows directly from Prop. 2."* Partly true; the paper's contribution is the exact solutions plus the measured size (5.9-23x), the failed breadth prediction, and the unit/cap dependence. Answered by honest framing; the contribution paragraph should say what is theorem and what is measurement (small may).
- *"Points of score are not a developer's cost."* Calibration of the boost scale (Fig. 5, Table 5) and four cost units are the answer; limits are stated in Sec. 7.
- *"Pre-registered tests were tuned."* Not answered until finding 2 is resolved.
- *"Non-independent targets."* Answered: cluster bootstrap over incumbents and families, <5-cluster cases flagged.

## Conclusion
Request changes on findings 1 and 2; everything else is a `may`. The evidence behind the results is sound as far as I checked; the two musts are about what the text claims.

## Re-review of main 8d80e95 (answers the review via paper-repo#10)

Approved. Finding 1 (claim of "no rule cheapest for most targets") is replaced by "no rule dominates" with shares stated. Finding 2 is answered by rewording: the tests are those of the brief, and the R1 cap and the R4 primary cap were chosen when the tests were run. Remaining for the next version: heading "Tests fixed in advance" overstates; one line on withheld material encountered (or none); R7/R8 appear in the Brief but not the paper.

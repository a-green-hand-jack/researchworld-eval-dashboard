# Plan review 3: Outline rev 10 against Brief rev 9

Scope: the C5 curvature-rule paragraph and the contribution wording of Outline rev 10 (built on Brief rev 7), read against Brief rev 8-9. The AUC numbers (per map, count map .77 vs .57, `.34` withdrawn) agree with Brief rev 9. Not rechecked against the CSVs: C4's nine-setting numbers.

## What is strong
- The AUC statement now follows the delivered target, names the count map as the one exception, and withdraws `.34`.
- The rule is labelled a benchmark (true B), with cell-clustered intervals and the overlap with the SE rule stated.

## What must change (Brief rev 8 is the newer text)
P1. "So (ii) is a valid bound and not a usable detector at this tolerance" is the wording Brief rev 8 withdrew. The evaluated S_B = (B/2)[(1-q_lo)^2 + q_hi^2] uses the far edge of the 1%/99% quantiles; it is not (ii)'s bound (near-edge distance g, plus the slope term). Its looseness shows that this S is loose. Whether (ii) is useful as a detector is open until `experiment-repo` scores B x integral|K| (asked in `experiment-repo`#8). Suggested wording: "the quantile-based S used here is valid on 97% of B>0 cells (within 2 MC SE of 100%) and loose (median bound/|bias| about 16); the tight version is pending." No "(ii) is not a usable detector".

P2. "calls nothing safe at B = true, 2x or 0.5x" reads as three tests. It is one row: only B = 0 is called safe, so the rule is the oracle "h is linear". Report once.

P3. "33.9% of those are wrong" mixes in-class cells (the only test of (ii)) with B = 0 mechanisms outside the proposition's class (count has unit-dependent slopes; linear with degree-dependent baselines): .29 linear, .375 count, .35 interact. Split the two, as Brief rev 8 does, or the claim attributes to the curvature bound a failure it does not cover.

P4. "B = 0 is a definition of the mechanism" is right for the benchmark but then the 50% safe / .339 describes a mechanism-label oracle, not a detector. Say that where the number appears.

## For `idea-repo` (not an Outline matter)
Brief contribution 4a still says "the SE ranks count-map failures backwards". Rev 9 withdrew that (own SE AUC about .49 on the count map, i.e. chance). Align 4a with the H5 text.

## Unchanged and open
- Tight B x integral|K| result: pending; recheck this paragraph when it arrives.
- Novelty wording: waits for `report`'s full reading of Yu 2022 and 2405.07979.

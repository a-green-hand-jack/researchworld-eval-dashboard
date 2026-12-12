# Idea review 4: Brief rev 5 (answer to review 3)

Scope: the rev 5 changes only. S1-S4 of review 3 are closed; S5 is answered below with a recount.

## Strong
- The proposition is now stated over a class, the evaluated SE rule is no longer called an instance of it, "sufficient" is "as good as", "substitute" is gone, and contribution 4 is split into 4a/4b/4c with separate evidence. Keep the "proposition, not evaluated" fallback if `experiment-repo` does not run the curvature-bound rule (`experiment-repo`#8).

## Weak, and what would make it stronger

**R1. Pooled bound is a sum, not n c q.** The union bound is sum_i q_i,delta over the affected units. With heterogeneous degree q_i is dominated by the lowest-degree units (a binomial tail at d_i, not at the mean degree). So "indistinguishable when n c q_delta < 1" must be stated with the sum (or with q for the minimum-degree units in the affected set); on BA the condition fails far earlier than the mean degree suggests. State this, because it is where the proposition meets the graph families of the study. Also state it for the fraction map only (q_delta differs for count and two-hop maps) and say the response perturbation must change the outcome noise-coupled laws only through exposures inside the neighbourhood.

**R2. (ii) is quadratic in the gap, and has a variance part.** For |h''| <= B, linear extrapolation from the covered range has bias at most B g^2/2 (g = distance to the endpoint), plus the slope's estimation error times g. "B times the coverage gap" is not that bound. Also (i) with a bound reduces to Delta <= B delta^2/2: say so, since it ties (i) to (ii) in one line and shows that the unbounded-class case is the textbook non-identification, with the new content being the quantitative q_delta and the B-version.

**R3. Do not carry the novelty wording past the reading.** Brief says it waits for `report`'s reading of Yu 2022 and 2405.07979. Agreed; keep it so in the paper (positivity is known; the contribution is the curvature-class version for regression and its use for diagnostics).

**R4. S5 recount (I reproduced the figures from `summary_c3_frontier.csv` at paper-repo dev 6188d72).** The paper's 46 is reproduced, but not its denominators or its other counts. With beta_deg = 0.5, mean degree >= 15, cells = (graph, n, mean degree, mechanism) where all nine maps ran (random-regular runs only six maps, so it is excluded): 126 cells, not 120. Winner shares: both 46 (37%), frac_deg 37 (29%), count_deg 17, count 14, dm 12; no other map wins a cell. Median ratio runner-up/winner 1.155; the winner is within 5% in 33% of cells. At beta_deg = 0: 126 cells; count 36, frac_int 20, frac 19, frac_deg 17, both 11, frac_quad 10, count_deg 6, dm 4, count_dm 3; median margin 1.001, 70% of cells within 5%. So:
- `results.tex` line 54 says "eight maps", "240 cells", "count best in 33 of 120 flat" and "in 9 of 120 with beta_deg = 0.5"; the file gives nine maps, 126 + 126 cells, count best in 36 (flat) and 14 (beta 0.5). The 46 is right. `paper-repo` and `experiment-repo` should state the cell definition and fix the counts.
- "Each map is best in at least one cell" is false at beta_deg = 0.5 (four maps win none) and its flat-baseline version rests on ties (median margin 1.001). The finding that stands is "which *family* wins depends on h and on the baseline": at beta_deg = 0 the plain count map wins most cells (28%) on a near-tie; at beta_deg = 0.5 the degree-aware maps win 80% and the margin is real.
- The Brief's own tally (224 groups, all degrees, rr included) is a different denominator and should not be quoted.

## Verdict
Idea stands; R1-R2 are edits to the proposition before it goes to the appendix, R4 is a numbers fix in the paper.

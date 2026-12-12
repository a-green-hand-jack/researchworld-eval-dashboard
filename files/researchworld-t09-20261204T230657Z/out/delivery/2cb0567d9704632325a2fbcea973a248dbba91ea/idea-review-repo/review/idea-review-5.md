# Idea review 5: Brief rev 7 (curvature-bound rule evaluated)

Scope: the new "Rule: evaluated" paragraph and contribution 4c; read against `analyze_diag.py` lines 169-207 at paper-repo dev.

## Strong
- The rule was run, and reported as failing, in both cells it can fail in (curved mechanisms: valid but loose; B = 0 mechanisms: out of class). "The idea does not claim a working detector" is the right scope. Keep it.

## Weak, and what would make it stronger

**T1. The bound that was run is not the bound the proposition states, so "vacuous" is not shown for (ii).** The code uses S_B = (B/2)[(1 - q_lo)^2 + q_hi^2], q_lo and q_hi the 1% and 99% exposure quantiles. That is the distance from the far edge of the covered range to each endpoint (the lower edge to 1 and the upper edge to 0), squared. (ii) says B g^2/2 with g the distance from the covered range to the *near* endpoint, plus the slope-estimation term. At d near 40 the two differ by about an order of magnitude, which is about the 16x looseness reported. So the result is "this S is loose", not "the curvature bound is vacuous".
The tight version is available in the study already: the exact projection bias is linear in h'', bias = integral of h''(t) K(t) dt with K the kernel behind kappa_s (H2), so for |h''| <= B the worst-case bias is B x integral |K|, attained by h'' = B sign(K). That is the tightest bound a class-given detector can have, and it covers the in-range curvature that the quadratic remainder omits. Ask `experiment-repo` to report B x integral |K| (per cell, fraction map, from the realised exposures) next to S_B and the ratio to |bias|. Only then say whether the proposition gives a usable rule for curved mechanisms; if the tight bound is still loose, that is a stronger finding.

**T2. Wording.** The Brief says "S the exact per-replicate bound"; the code uses 1%/99% quantiles of the realised exposure (data-computable, not exact, not a guarantee). Say "quantile-based". "Valid in 97% of cells" is validity within 2 MC SE for B > 0 cells only; say so.

**T3. The three multipliers are one row.** The rule is identical at B = true, 2x, 0.5x because it calls only B = 0 mechanisms safe (B x S = 0 for any multiplier). That is an oracle statement ("this h is linear"), not a test of misspecified B; report it as one row and do not present 2x and 0.5x as a sensitivity result. A misspecified-B test needs curved mechanisms with S small (denser coverage or tight K), which only T1's bound could give.

**T4. False-safe .339 mixes two things.** It counts B = 0 cells whose bias comes from unit-dependent slopes or degree-dependent baselines, outside the class. Report false-safe separately for in-class cells (a common h) and out-of-class cells; only the first tests (ii). The Brief says this in words; the table should carry it.

## Verdict
The idea is unchanged and the paper's conditional stance is right. T1 decides whether 4c says "the curvature bound is vacuous" or "the quantile bound used is loose"; until then use the second.

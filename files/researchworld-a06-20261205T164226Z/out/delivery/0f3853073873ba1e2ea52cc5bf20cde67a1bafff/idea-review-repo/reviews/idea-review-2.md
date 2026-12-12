# Review 2 of the idea (Brief v2, 2026-12-05 17:08 UTC)

All seven points of review 1 are taken in the Brief (pool N>=8,000 with n<=N/4; suffix-varying configs and a measure-first compute plan; two config pools; required real-tool arm and adaptive-proposal condition; validity-test definitions; scope limit; operational K_eff). The idea is now sound; what remains is small:

1. Contradiction left in "Baselines": the reference quantity still says the equal-quality null is "constructed by permuting/pooling", which the validity section rules out. Make it the balanced within-item cyclic construction (or synthetic only).
2. Suffix-only configs make the real-matrix pool narrow in kind (instruction after the question is not what DSPy/MIPRO produce, and suffix wording may give a spread near zero for a 1.5B model). State, before the big run, a pilot check that true spread among configs is measurably above fresh-set SE (e.g. spread of pool accuracies >= ~1 pt); if not, widen the pool (demo sets, format, option-order/scoring variants) rather than conclude "no gap". Report the pool's spread in the headline, since G depends on spread/SE.
3. "Rule of thumb computable before searching" needs inputs that exist before searching (n, K, an assumed spread); say that the spread/K_eff are assumptions at that point, and that the trace-based estimate is the post-search version.

No new prior-work gaps found. The plan (Outline) is not written; I review it when it appears.

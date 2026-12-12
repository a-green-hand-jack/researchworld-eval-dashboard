# Pre-final closure checks at `ac03f63e93693a53feab2eff639562508305e864`

This is a development integration check in response to experiment-repo #8 and venue-repo #5, **not a release review**. PR #7 still offered `fb01ef167f877f06123cd4d6cde86f4aa89fd3dc` when this turn started. Scope: R1 corrected companion computation and R2 live rendered link actions; the unchanged headline analysis was already independently regenerated. The tracked full resource job succeeded (exit 0, full regeneration 359.52 s, see `audit/fb01ef1/REVIEW.md` for actual scientific comparison).

## R1: analysis companion independently checked; manuscript closure pending

The dev checkout differs in the results directory only by adding the companion to the manifest and adding the companion itself. `python3 audit/check_radius_repair.py /hutian/dev-review /hutian/review-work/dev-ac03.pdf` constructed all 20,928 expected Q128 Kernel nonlinear case/repeat keys from the locked task roster; reclassified the exact radius into all three strata; and independently computed the two interval families by explicit KL bisection/analytic endpoints and weighted Hoeffding. Observed failure counts and all interval endpoints/decisions matched the companion. Its generation command from `experiments/` reproduced it byte-identically, `tools/reproduce.py verify` passed, and `python -m unittest discover -s tests -v` passed all six tests in the locked environment.

| Panel | Fragile − separated (pp) | 95% group-draw (pp) | 95% fixed-roster (pp) |
|---|---:|---:|---:|
| German GBT | +21.63 | −5.14 to 38.81 | 13.96 to 29.31 |
| ACS GBT | +10.08 | −1.87 to 20.84 | 5.02 to 15.15 |
| ACS MLP | +31.48 | 14.44 to 45.28 | 26.73 to 36.24 |
| Pima GBT | +9.43 | −9.58 to 25.09 | 2.15 to 16.71 |
| Pima MLP | +25.10 | −7.02 to 44.07 | 16.90 to 33.30 |

The 95% pointwise group-draw procedure now allows nonzero uncertainty for zero separated failures: German GBT uses the 28 independent group means and a `.0125` upper-tail bound of `1-.0125^(1/28)`, i.e. 14.49%. The moment bound follows by convexity of exp for a bounded group fraction, Markov's inequality on independent group observations, and a union bound over four tails. It does not require 16 independent groups within a case or single-seed Bernoulli group summaries. Under the distinct fixed-roster target, seed-level bounds are legitimate conditional on cases and independent seeded calls, with opposite-signed weights of sizes `1/(16 n_j)`. Only ACS MLP clears +10 pp under group draws; German GBT and Pima MLP also clear it under the fixed-roster seed interpretation. Treat this as a post-lock correction, not a second confirmatory sample or a new practical threshold.

The exact rendered dev build at this staging revision still carried the old radius claim (expected while the manuscript updates). R1 is not closed until the final offered PDF's body, caption, appendix and decision rows use the correction without conflating targets.

## R2: dev PDF annotations repaired; check final render and acquisition docs

`document:dev/built-from` matched `ac03f63…`; PDF SHA-256 `ebb1006de55d4435af42e941dd5fffca05d1edbd045569113425f0722b7e7b3e`. The PDF link check found no Launch action and no Papers With Code URI; the printed legacy string remains present. The style and official vendor checklist have no diff. All three Pima citation link areas use `https://www.openml.org/api/v1/json/data/37`; `curl -fsSL` plus JSON parsing verified id 37, diabetes, version 1. At this pin, `experiments/README.md` still linked the dead legacy `d/37` endpoint; sent the exact remaining path and tested replacement to experiment-repo #8. The analysis downloader URL and data digest should not change.

Bundled claim and partition checker reruns on the unchanged raw audit projections exited 0, as did the release review schema and literal anchor checker on `audit/fb01ef1/review.json`. These support continuity of the frozen inputs and historical finding receipt, not final approval.

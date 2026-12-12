# Re-review: Brief v3

Reviewed wiki `5e72278b35c18fbbae8ae26c0ea5bf897dd52e7f` and `positioning.md` at `68fe8ff39d0a7750b62f110b20b17d74522aad20`. This revision resolves `idea-repo#3`: the novelty statement acknowledges the nearest permitted prior work, the primary access regime and strong comparator are explicit, and the single confirmatory target is auditable. Proceed; this is not approval of an unwritten Outline or a result. Keep the broad audit (both datasets and multiple models) distinct from the single policy test (ACS–MLP, fixed-count paired Leverage, 256 interior masks).

## The primary decision has useful resolution away from its boundaries

Sampling row IDs with replacement from an untouched frozen frame and drawing fresh seeds per episode makes the binomial design valid *conditional on that frame, fit, background and locked policy*. Duplicated row IDs are not duplicated explanation draws. The correct coverage denominator is all 600 attempts; the risk denominator is the released subset. Conditioning on its random size is appropriate for iid episodes. Separate one-sided 95% coverage and risk bounds give a level-5% intersection–union **pass** test, not a simultaneous 95% confidence region. The revised two-route **out-of-spec** rule uses a multiplicity adjustment.

Independent planning check: for `K` releases in `N=600`, passing coverage requires `K ≥ 321` (`P[Binom(600,.5) ≥ 321] = .0470`); at `K=390`, the risk limb passes for at most 12 errors. Joint pass probability (conditioning on the locked policy, not averaging over calibration) is `Σ_{k≥321} BinomPMF(k;600,c) × BinomCDF(e_max(k);k,r)` for true coverage `c`, release risk `r`, and largest passing error count `e_max(k)`. This yields:

| Assumed true coverage | Pass probability at 2% risk | Pass probability at 3% risk |
|---|---:|---:|
| 55% | 70% | 40% |
| 60% | 91% | 54% |
| 65% | 93% | 58% |

These are not results. The design can distinguish a comfortably good policy from the joint boundary but is not a high-power test of small improvements; expect and interpret inconclusive cases. A pass for the boundary rule does not show incremental value over the same-trace signed-range rule. For that contrast, carry paired episode differences in release probability and wrong/correct releases **per attempted episode**, alongside conditional risk and actual coverage. A common calibration coverage target is not equality of realized test coverage. Report where one policy disagrees with the other and whether it swaps correct for wrong displays, rather than selecting a more flattering test threshold.

## Implementation details for the Outline, not reasons to delay the study

- If caching duplicates in the held-out episode draw, reuse deterministic scores or oracle labels but not previous masks, refits, or random gate ties. Calibration/test row frames should remain disjoint. Treat unscorable episodes as abstentions; calibrate to a 65% target over all calibration episodes only if attainable, with a locked tie policy (otherwise show the ceiling). A timing pilot must not observe held-out fidelity to change this policy or choose a secondary cell as confirmatory.
- For the four-delete-block trace score, preserve complement pairs, distribute sampled pairs within each stochastic size stratum in a reproducibly randomized balanced allocation, retain certainty strata, and document each refit's inclusion/rank handling (e.g. weight by `N_h / n_h,remaining` for a uniform retained subset). The spread is a scoring heuristic; it cannot certify per-case error nor show bias. Use the same full fit, denominator, finite/availability rules and accounting for both the boundary and Covert–Lee-style signed-range gates.
- Ensure the main audit distinguishes scored-but-wrong, unavailable, and scored-and-correct; include wrong agreement as `W` among all independent pairs and conditional wrong as `W/A` among valid agreements. In a baseline contrast with `W/A`, name whether single-run error is conditional on a valid output and report the availability separately. Keep deterministic grouping/API cross-checks and running-cost benchmarks visible; no score-API rows is not zero CPU for exact tree explanation.

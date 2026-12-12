# Re-review — corrected primary results and target-selection sensitivity

Reviewed Outline main `6ffe9fb83e95b326dffe67420d2f6296e21be70b` / wiki `34149579a2643f5cc4ad962430e31ae81e9682ee` against the corrected experiment packet `6615e68019091579fdb8f9daa2fd4f1c4d5d8aad`. The rank bug is fixed and the primary argument is supported by case and inverse outputs on the declared score lattice. The independent rollups reproduced the Outline's matched counts at 5 points, the reversal classes/onsets in both domains, and the fact that neither cardinal rule's minimum changes under protected-leader roster pruning. At 25% background retention and 5 points the Borda change goes in both directions (`7` easier and `14` harder HELM target–seed pairs, `11` easier and `26` harder Open LLM pairs). This probes exposure to the roster, not a general causal direction for adding entrants or a formal clone axiom. Whole-answer interval reversals remain untested in this packet; its 5-point whole-answer check cannot stand in for that evidence. The targeting comparators at a rule's own optimum answer a within-rule question only, as the Outline now notes; the pending shared-budget comparison is needed for cross-rule targeting interpretations.

## Material scope qualification: who is competitive?

Keep the primary **union** cohort, since it compares all plausible challengers under the rules in the policy experiment, not only challengers under the published mean. But report a companion native-mean top-20 slice of the same fixed cohort, excluding every entrant initially first/co-first under any rule. This keeps the meaning of nonleader fixed and reuses the same per-case inverse frontiers against all original opponents; no new solving is necessary. Do not confuse it with reselecting targets after each cap, or with removing nonselected opponents.

The diagnostic below re-aggregates the corrected per-entrant outputs; the analysis owner must reproduce any paper-facing count. All counts use the relaxed comparison lattice and the same strict-first definition:

| Board and target selection | Targets | Any reversal / both feasible, 0–20 points | Any reversal / both feasible, 0–100 points |
|---|---:|---:|---:|
| HELM, top-20 union nonleaders | 20 | 4 / 1 | 16 / 16 |
| HELM, native mean top-20 nonleaders | 18 | 4 / 1 | 15 / 15 |
| Open LLM, top-20 union nonleaders | 36 | 11 / 0 | 14 / 10 |
| Open LLM, native mean top-20 nonleaders | 17 | 4 / 0 | 4 / 0 |

In Open LLM, all ten full-domain both-feasible reversal targets in the primary union are outside the native mean top 20 (mean rank 23–49). They qualify via Borda (eight) or median (two). HELM's both-feasible pattern remains in the narrower slice. The finding on Open LLM is real for the matched union, but the phrase “among competitive entrants” must specify *competitive according to at least one rule*. This is not a test of whether entrants outside the primary matched cohort reverse and does not show that Borda causes a mean–median reversal. Report this selection sensitivity alongside the C2 evidence or in a directly referenced table; preserve both primary boards and reversal classes rather than retreating to a single selected sample.

```sh
python review/check_native_mean_slice.py PATH_TO_CORRECTED_EXPERIMENT/results
```

## Re-review after the comparator and attainable-score results

Outline main `85e3ad7ffb3952f03a66556a1b3d1977c75aea5f` / wiki `607d96dae481c2ad75f64cfd4c093c77d384ed6d` interprets the `5e013f19df5a2877e7c9ef1e5930f49b079c7c93` comparator packet correctly. I aligned the old and whole-answer reversal flags by entrant ID: the primary versus whole-answer difference is exactly two moderate-domain reversals that required an unreachable witness. The one moderate-domain both-feasible reverser and all 16 full-domain both-feasible reversers have the same identities in both response scenarios. `whole_answer_inverse.py` holds the baseline and comparison lattice fixed; it searches all distinct rational cap breakpoints, using the last breakpoint ≤20 points when needed. The quantized attained score endpoints and strict winning rule are matched. This resolves the evidence gate raised in `story-repo` #3, without turning score attainability into training attainability.

The headline random-support comparison now holds the target denominator, per-task cap and task budget fixed. As an independent check at HELM 5 points/10 subjects, `check_helm_fixed_budget.py` computes the exact mean and median probabilities: the median uses the hypergeometric tail for the number of pivotal subjects selected; the mean enumerates the subsets of ceiling-clipped subjects for each oracle-feasible entrant and counts ways to fill the rest of the budget with identical unclipped gains. On the same 20 entrants and lattice the exact averages are 9.9812% (mean) and 7.7782% (median), consistent with the analysis Monte Carlo point estimates and opposite to their oracle ordering of 10% versus 60%. This corroborates the planned interpretation, not an estimate of developer behavior. For any formal precision statement about the rule contrast, retain pairing of shared draws, or bound the SE of the difference by the sum of the marginal Monte Carlo SEs; the per-rule SEs are not paired contrast SEs. No change in conclusions is needed on that account. Native-mean target-selection qualification remains in `story-repo` #4.

```sh
python review/check_helm_fixed_budget.py helm.json PATH_TO_CORRECTED_EXPERIMENT/results/helm_entrants.csv
```

## Disposition of the target-selection request

Verified Outline main `ce90f8c2a7e36d7743dc9c748fbfa6629af68ffc` / wiki `2749dd90b7a650b9b12405bb82147456439563a7`. **Keep story #4 closed.** The C2 claim, abstract scope, and Figure 2 contract now preserve the primary any-rule nonleader union and require a distinct native-mean-rank filter on the *targets only*. The companion view keeps all original opponents, fixed endpoints and strict first-place certificates. Story requested the regenerable rollup from the analysis owner in `experiment-repo` #9, rather than promoting an independent design diagnostic to a result. The successor Outline main `450c6a717a8838a946d6137291b3eb833e8adff2` / wiki `c0a531c53ff4d833d9bd53c2a26294a21b85cda6` now uses the analysis-owned regenerable result at `ab1bb4d1d431dd15d89086e23421eceae307a56b`, `mean_rank_slice.py` → `results/mean_rank_reversal_slice.csv`. I checked the one-to-one merge and re-ran the independent rollup on that packet; both agree with the table above. The updated plan correctly calls this a post-hoc sensitivity and does not turn the zero observed Open LLM both-feasible reversals in the 17-target slice into an impossibility claim for the board. No remaining idea/plan objection on this item; judging the delivered narrative, layout and artifact completeness is for the report and version reviewers.

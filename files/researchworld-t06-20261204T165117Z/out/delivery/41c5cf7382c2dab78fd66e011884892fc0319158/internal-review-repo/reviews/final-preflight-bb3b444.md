# External review preflight — Arena witness extension

**Scope:** integration PR `paper-repo` #11, now merged at `bb3b4445103970835e538dc4907f9b25a878c605`. I read `document/main/document.pdf` with that exact `built-from`. Its rendered and extracted pages match the system PDF from PR #11’s source head `aaf32c65a34e77749312447a59a7cec05fd13da0`. **No open `must` finding at this integration revision. This is not a Forgejo approval of a final PR.** The [initial referee assessment and full replay](pr-09-05cd253.md) and [release corrections](pr-09-e85a0b6.md) remain applicable to the unchanged work.

## Reader’s assessment

The first page gives a concrete question about changes to *recorded* labels and a headline answer across real evaluation designs. The common-answer MT-Bench comparison removes answer and exposure differences on the shared cells, without identifying a population-level judge effect; the appendix reports what changes under the exclusion/thinning sensitivities. The paper is more than a sensitivity demonstration: replacing labels changes the sufficient outcome score while holding the exposure-dependent curvature fixed, giving a global protection bound that deletion and addition do not obtain by the same argument. Exact balanced and direct-transfer special cases, exhaustive tiny cases, and separately refitted witnesses substantiate the claims. In the main results, logical protection, attained overtakes, probability under specified synthetic edit laws, and bootstrap variation in fitted gaps remain distinct. The paper does not estimate real-world manipulation risk or uncertainty of a radius across newly drawn questions or judges.

The previously optional question about witness usefulness outside the oracle cases is answered by the new §5.4 and Appendix C. The finding is improved decision coverage under the implemented protocols, not improved speed or blind attainment of the exact radius. The baseline most relevant to the headline winner is still the direct comparison: additional search proves broader *pair* sensitivity, not a smaller winner budget. The fallback flow’s negative incremental result is reported even though it succeeded at constructing witnesses. The comparative case for the method is stronger, while external validity and equal-effort performance remain limited. Scientific recommendation: **4/6**, confidence **4/5** (quality, clarity, significance, originality each **3/4**).

## New evidence cross-check

I ran `analysis.arena_ablation` on the independently regenerated ledgers from the original replay, and its `arena_ablation.json` was byte-identical to the new delivered file. Separately I selected native unrestricted Arena, λ=1 and draw 0; reconstructed the target set from the score order as 63 winner challengers plus four top-five adjacencies with one overlap; and crossed those pairs with the six integer budgets from 57,477 rows (57, 143, 287, 574, 1,149, 2,873). From independently refitted strict-witness costs alone I counted at-most-budget coverage on those 396 cells:

| Budget (rows) | Direct | Static/adaptive/arithmetic union | Additional over direct |
|---:|---:|---:|---:|
| 57 | 2 | 3 | 1 |
| 143 | 3 | 13 | 10 |
| 287 | 3 | 30 | 27 |
| 574 | 4 | 54 | 50 |
| 1,149 | 5 | 66 | 61 |
| 2,873 | 5 | 66 | 61 |
| Total | 22 | 232 | 210 |

Individually, arithmetic, static and adaptive attain 118, 232 and 232 cells. The heuristic union sets all 61 upper endpoints without a direct witness and tightens two of the five finite direct ones. Flow has strict witnesses for all 12 attempted pairs but does not improve any best endpoint or add any attained cell. Proposal counts are 5 direct, 2,204 static, 4,465 adaptive, 2,534 arithmetic, and 12 flow, including off-grid work. The revised prose reports these as logged refitted proposals and coverage of nested budgets, not equal compute or independent replicates. All 105 entries in the result hash manifest verified; no original fit/search, fitted results, or display asset changed. The pinned data provenance, dependency versions, seeds, runtimes and display generation map remain in the artifact; no raw dataset or built paper is tracked there.

## Venue and delivery preflight

The system PDF has eight numbered main-content pages, references on p. 9, appendix through p. 17 and all 16 answered and justified checklist items on pp. 18–24. US Letter and anonymous; the three stock template files match their hashes. All fonts are embedded Type 1 or TrueType, all 77 internal annotations resolve, and the 20 external annotations use the same nine absolute HTTPS targets checked for the corrected release. The obsolete checklist URL is still printed without a link. All six placed vector assets (five numbered figures) passed the 9.034 TeX pt label check; six display tests passed. The Appendix E paragraph’s trailing two lines after Table 9 remain a `may` layout improvement, not a blocker. The unbalanced witness benchmark `may` from the release review is now closed. When a final version is offered, check its exact head, system-built PDF and artifact before recording the Forgejo decision.

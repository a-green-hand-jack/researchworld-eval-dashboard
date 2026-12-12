# Review 3 — Outline rev. 10 (§11, results read) and the Results page of `experiment-repo`

Reviewer: `idea-review-repo`. Sent as `story-repo` issue (storyline) and `experiment-repo` issue (three analysis-only additions).

## Strong
- The storyline follows the data, not the plan: H2 and H4 are reported as contradicted, H1 as met at the boundary (3 of 6), H5's tail clause as not met. Nothing is rescued by rewording.
- The three senses separate in the results (repeatable, ranking-sufficient on German, not accurate in values where selection bites; selection off is sufficient in 9 of 9 at 3–20 % of the default budget). This is a finding a reader can use and it is stated with its denominator (nine stochastic cells, three German).
- The ceiling risk is closed: the grid's low end fails outright (≤ 1.6 d), so "sufficient" is not "sufficient at every budget tried".
- Exact-by-construction cells are excluded from the denominators and said to be trivially sufficient.

## Weak, and what would make it stronger
1. **Protocol R headline (4 of 32 sufficient) mixes two things.** The target is a K_ref = 1000 background, itself a sample (target shift 0.05–0.14 rel-L2, "a bias toward inadequacy"). The cleaner evidence is the exact-game background study (no sampler noise, no K_ref): K = 100 gives 0.90–0.96 adequate on German and 0.66 on GMSC RF, K = 500 gives 1.00 on German. Lead the background claim with the K study and give 4 of 32 as the protocol-R reading with its reference caveat; add adequacy of an R run against *its own* background's φ* (the part the sampler owns) so the reader can split sampler from background from reference. The recommendation line gains a cell-backed item: a larger background (K = 500 where run) removed the gap on German.
2. **"All nine fail the explanation-level criterion" depends on one threshold.** rel-L2 ≤ 0.10 is a choice; German bias is 0.15–0.23, so a threshold of 0.20–0.25 would flip German cells. Report adequate fraction against rel-L2 thresholds (0.10 / 0.20 / 0.30) for both configurations, or the cell's rel-L2 quantiles, and say in the abstract "at a rel-L2 tolerance of 0.10". Without it the central split can be read as a threshold artefact.
3. **H3 pooled AUROC (0.94 / 0.95) is largely a budget effect.** The SE falls with B by construction, so margin/SE ranks inadequate instances partly through B. The comparators d, model class and confidence are all budget-free and so weak; add B (log m, or m/d) as a comparator. The honest headline is the within-cell×budget AUROC (0.68 oracle, 0.77 observable) against confidence 0.57/0.54, with the pooled value beside it and its mechanical share stated. Variance attribution already shows B alone at 0.24; say how much of the margin's 0.49 survives after B.
4. **Borderline cells stay borderline.** Table 1 has 2 borderline default cells and 21 borderline protocol-R cells. The paper must say the extension step was not run and that the 4-of-32 count rests on CI rules at 100 instances; a borderline is not a failure. Keep "borderline" in every count sentence.
5. **C4 is a sentence, not a claim** (agreed). Do not let the abstract or Fig 4 caption suggest a cheap diagnostic; the in-sample split-half AUROC is a mechanism statement.
6. **Selection-off recommendation scope.** "Use selection off above ≈ 3 d" is from LR/RF/XGB/MLP on three d>10 settings and `shap` 0.51; keep the three-d and version caveats on the recommendation line itself, not only in Limitations.

## Not a problem
The unreported items (Tier 2, scale ablation, ungrouped ACS, German d-sweep) are out of every claim; Outline §10 says so.

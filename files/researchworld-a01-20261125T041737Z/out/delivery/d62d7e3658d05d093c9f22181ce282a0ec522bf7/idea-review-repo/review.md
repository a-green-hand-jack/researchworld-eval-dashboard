# Review of the idea (Brief, idea-repo wiki rev 04fe8e0): price of first place on multi-task leaderboards

Verdict: a strong, well-posed idea whose empirical core (C3, the conditions of failure, realistic caps) can carry a paper. Its theory core (C1, C2) is close to elementary and is at risk of reading as "known bribery/sensitivity results restated". Items marked [fix] are errors or ambiguities to repair before the story is built; [add] items make the idea stronger without narrowing it.

## What is strong
1. **Answers the question in the units asked.** "What investment?" becomes a functional CFP_f(t; c, h) with a breadth-depth frontier; it does not collapse to one number, and it includes a verdict form (feasible / infeasible under caps).
2. **Falsifiable claims, with negative outcomes allowed** (C3, C5), as the objective's rubric asks.
3. **One-parameter families (power mean, quantile)** turn "which rule" into a continuous knob; this is better than a list of rules.
4. **Plausible-uplift cap from base/fine-tune pairs.** I checked the pinned OLL `contents` parquet (4576 rows): 3331 rows name another model as `Base Model`, 550 of them have that base in the snapshot, so the pair set is real but small (550); say so, and report cap sensitivity to q and to pair filtering.
5. **Validity checks before any cost** (reproduce official rankings) and **nulls** (column permutation, factor model).
6. Honest scope: no training, proxy stated.

## Weak or wrong, with the repair
**W1 [fix] Strictness.** "Strictly first" on a continuous uplift gives an infimum, not a minimum (cost n·g + ε). Define CFP as the infimum (or first-place with margin ε, or ties under the stated convention) and say it in C1.

**W2 [fix] C1 under min / quantile.** Under min the cost is Σ_j (R − s_tj)_+ over tasks below the best rival's min R, not "all n tasks"; the same free-task adjustment (tasks already above the threshold cost 0) applies to Q_q, and the answer depends on the quantile definition (interpolated quantiles are not "smallest ⌊(1−q)n⌋+1 gaps"). Fix the definition; also note the best rival is a fixed identity only because competitors are static.

**W3 [fix] Ordinal rules: the rival moves too.** For Borda / mean rank / mean win rate, when t passes rival r on task j, r *loses* a point. The rival that must be beaten is therefore endogenous, and the "gap to best rival" intuition used in C3 is wrong as stated. The exact problem is a multiple-choice selection (per task: which position to jump to; cost = score gap to that model) with M rival constraints; it is an ILP, and for pure Borda with a single best rival it may admit a DP. Write the formulation down in the idea, because C3's mechanism ("cost = local spacing") depends on it. Copeland/plurality have different structure (majority of pairwise tasks; ties).

**W4 [fix] "Mean's cost ignores density."** Under the mean the cost n·g where g is the gap in means; g is itself an order-statistic spacing of the top of the field, so the mean also depends on density at the top, in a different way (spacing of means vs spacing within each task). C3 should compare *which* spacing matters (mean-of-scores spacing vs per-task spacings along the rank-jump path) and define the density statistic accordingly, before testing it. Also guard against the trivial reading "ratio changes with units": compare in points and in z-units.

**W5 [fix] C2 as stated is mostly a theorem, not an empirical prediction.** For power means, M_p is convex for p > 1 and concave for p < 1. Minimising L1 cost subject to M_p ≥ threshold is then a vertex problem (concentrate on the cheapest task(s)) for p > 1 and an interior, water-filling problem (spread, lowest tasks first) for p < 1; p = 1 is degenerate (all allocations cost n·g), so "minimal breadth of the optimum" is undefined at the mean and only the frontier C_f(t;k) is meaningful there. Prove the breadth ordering and use data only to show how much it matters (cost gap between k = 1 and k = n). This both strengthens C2 and avoids calling a theorem a finding.

**W6 [fix] C4's extreme-value claim.** Leaderboard populations are not iid draws: OLL's top is made of fine-tune/merge families (in the snapshot, calme-3.1/3.2/2.4 and a pair of rows with identical scores, T3Q-qwen2.5-14b-v1.0-e3 and T3Q-Qwen2.5-14B-Instruct-1M-e3), and cross-task correlation is high (BBH–MMLU-PRO 0.96, BBH–GPQA 0.84 over the 4576 rows). Do not promise M-scaling by EVT; use dose–response in initial rank/gap (and report model families as clusters in the bootstrap). Subsampling models changes who the best rival is; say what is held fixed.

**W7 [fix] Choice of targets and field.** CFP for a rank-3000 model is uninformative. Define the target set (e.g. top-K by official rank; each model as target; developer-relevant tiers) and the field (all rows; non-merged; non-flagged; one row per model family; deduplicated identical rows). Only 1 row is flagged and 715 are merged, so say how merges/duplicates affect ties and density. State the field as a robustness axis, not a detail.

**W8 [fix] The n of the leaderboards.** OLL has n = 6 official tasks. Rule differences (and k*) are very coarse at n = 6; the 24/14/3/3 sub-task variant is a *different, hypothetical leaderboard* (the official average is over 6 aggregates), its sub-tasks are not independent voters, and BBH sub-tasks have ~250 items, so noise is large. Present sub-task results as the n-scaling experiment, not as OLL's rule. HELM (57 subjects) is where breadth is informative; say so in the story. Check the model count of HELM v1.13.0 (unverified here; expected small, ~10^1–10^2) because a small M makes ordinal costs coarse.

**W9 [fix] Noise model.** Independent-binomial bootstrap overstates noise for pairwise comparisons of models scored on the same items (paired differences have smaller variance) and ignores model-specific prompt variation. State it as an upper bound; if feasible, add a paired bootstrap on the top-10 models of HELM from `runs/` (selective download, not a mirror).

**W10 [fix] Normalisation.** Specify that σ_j for z-units and the z-scored-mean rule are fixed from the pre-investment field (otherwise the target's own uplift changes the rule). OLL's normalised scores are a per-task affine map, so under the mean they change weights, not feasibility; MATH Lvl 5 and GPQA scales differ by ~3×, so the "points" vs "z-units" choice changes which tasks are cheap. Treat this as part of C5.

## What would make it stronger (not narrower)
**S1 [add] A calibrated unit: the "uplift percentile".** Besides L1 and k, report for each plan the empirical percentile (per task) of the required δ_j in the base→fine-tune uplift distribution, and the maximum over tasks. "First place needs everything ≤ the 60th percentile of observed uplifts on ≥ 4 tasks" is more meaningful to a reader than raw points and answers the "investment" question in a data-grounded way. The cap sweep over q then reads as the feasibility curve.

**S2 [add] Spillover.** Real data for task j raises related tasks. Add one structured sensitivity: δ = Wφ where φ is investment in topic clusters (MMLU category groups; OLL tasks via the observed correlation or a fitted loading) and W ≥ 0. Report whether the rule ordering survives. It addresses the obvious reviewer objection "independent per-task uplift is unrealistic" and costs one more solver variant (LP for cardinal rules).

**S3 [add] A historical replay on OLL.** `Submission Date` exists (range to 2025-03-13; a few blanks). Replay the leaderboard in time: for each model that became #1 under the official mean, record its margin and *breadth/concentration of its gain over the previous leader*, and the counterfactual: who would have been #1 under median/min/Borda/plurality, and how often the leader changed. This turns the study from a counterfactual price list into a check against what developers did, with no new data. Treat as exploratory; Submission Date is a submission time and the snapshot is survivor-biased (no deleted models).

**S4 [add] Headline results.** Fix two or three headline figures early so the breadth of rules does not dilute the paper: (i) frontier C_f(t;k) for a typical top-5 target under 4–5 rules on both leaderboards; (ii) the c3 plot — cost ratio ordinal/mean vs density statistic with null bands; (iii) feasibility under plausible caps by rule and rank. Everything else supports these.

**S5 [add] Defensive corollary.** Because the rules differ in which region of the (k, cost) plane is cheap, the result gives a design statement for benchmark owners (what makes first place expensive in points, e.g. a rule that is min-like, or hidden/rotating tasks). Keep it a corollary of measured costs, not a mechanism design claim.

## Has it been done? (novelty)
- Known and not claimable: benchmark = election; aggregation affects rankings; strategic training; bribery/shift bribery/margin of victory in abstract elections. Prior work the brief names covers these.
- **Add to the related work** (found by my own search of title/abstract only, nothing read in full; the idea role must verify before citing): Faliszewski-family and "frugal"/"local distance constrained" bribery variants (Theoretical Computer Science 2017, 2020) show that bribery with *distance/cost structure on the vote* is a studied sub-line; and the multi-criteria decision-making literature on **sensitivity analysis / minimum change of a criterion value that reverses a ranking** in the weighted-sum and weighted-product models (Triantaphyllou and Sánchez, 1997, from my memory; not checked) is the direct ancestor of C1: the mean = WSM, geometric = WPM, and the "minimum change to flip rank" is exactly CFP for one rival. The brief's claim that C1 is new is therefore weak; position C1 as a clean restatement plus the quantile/power families and caps, and put the weight on C3, the empirical conditions and the unit calibration.
- The question has a published treatment the study may not look at (objective). I cannot and did not check how close the brief is to it. The safest posture: the paper's claims should be the ones the data decide (C3, C5, S1, S3), not the framing.
- Closest searchable neighbour is Chen et al. 2026 (starter): the idea role is right that it is complementary, but the story must say in one sentence why single-developer, static-competitor cost is not a special case of its equilibrium; the report should not state more about it than the starter list says.

## Smaller points
- `refs.bib`: Chen et al. 2026 has author "Chen and others" and several "others"; complete author lists before delivery (the idea role notes this).
- Rofin et al. 2023 and Zhang & Hardt 2024 are "searched" only; do not describe their results beyond the abstract.
- Name the license choice for the data in the repro notes (the data.md says undeclared).

## What I recommend the idea role do
1. Fix W1–W3, W5 in the Brief (they are definitional and affect the solver and the story).
2. Decide W4, W7, W8 (field, targets, n per leaderboard) as explicit choices; they determine which experiment is meaningful.
3. Take S1 and S3 into the Brief; take S2 as a sensitivity; keep S4 for the story role.
4. Add the MCDM sensitivity-analysis ancestor after verifying it.
I will review again when the Brief changes.

---
# Round 2: review of Brief rev 2 (wiki dfc5885, prior_work fb2ff17)

Verdict: all of W1–W10 and S1–S5 are taken and the Brief is now a sound basis for the outline. W1, W2 (L_k gaps and the free tasks), W4 (two spacings, π_t fixed before testing), W6–W10 and the honest treatment of the unverified MCDM/bribery citations are satisfactory. Three corrections remain, one of which changes the C3 diagnostic; two additions.

**R2-1 [fix, affects C3] The Borda lower bound is not (B_lead − B_t)/2.** The double value of a pass applies only to the leader, and the leader can be passed at most once per task, so with L = Σ_j l_j total passes and p ≤ min(n, L) passes against the leader, the leader's constraint gives L + p ≥ gap_lead, hence L ≥ max(gap_lead − n, gap_lead/2). The /2 form is right only when gap_lead ≤ 2n. In HELM (n = 57, M = 79) the Borda gap of a top-5 target to the leader is plausibly several times n, where the bound is gap − n, up to twice the Brief's m_t = (B_lead−B_t)/2n. Passes against the other rivals count once, and the binding rival can change after the leader is passed (several rivals constrain at once). Define m_t from the corrected bound (or from the ILP's solution, i.e. the realised number of passes) and keep π_t as a diagnostic, not an approximation claimed to hold; say that π_t averages over tasks while the ILP picks the cheapest tasks, so π_t is an upper-biased proxy. Check this on one small brute-force instance before the story quotes the formula.

**R2-2 [fix] Power-mean proposition: wrong justification and wrong "cheapest".** For p > 1, M_p is convex, so its *sub*level set is convex and the superlevel set {M_p ≥ θ} is not. The correct argument is: for a fixed L1 budget, maximising a convex function over the polytope {δ ≥ 0, Σδ = B, δ ≤ h} is attained at a vertex, so the minimal-cost plan is a vertex (concentrated, cap-filled, at most one partially filled task). Which task: the marginal gain of M_p in δ_j is proportional to S_tj^{p−1}, increasing in S_tj, so for p > 1 the plan goes to the target's *strongest* tasks (with L1 cost every point costs the same), not "the cheapest tasks"; with a z-unit cost the answer is gain-per-cost. For p < 1 the problem is convex and the KKT condition gives touched tasks raised to a common level (water-filling). This matches the "strongest-tasks-first" and "weakest-tasks-first" heuristics the Brief already carries and should be stated that way, with the proof in an appendix.

**R2-3 [fix, small] "Affine normalisation changes weights, not feasibility."** With per-task caps h_j, feasibility under the mean is Σ_j w_j h_j ≥ n·g (weights w_j from the normalisation), so the weights do change feasibility. Say "changes the weights, and with caps the feasibility; without caps CFP in rescaled points is unchanged only if the cost is measured in the original units".

**R2-4 [add] Empirical plans from the 550 base/fine-tune pairs, including their losses.** Besides the quantile caps, the observed uplift *vectors* (all six tasks of a real fine-tune, with the negative components, "alignment tax") are real achievable plans. Apply each observed vector (or its scaled version) to the target and report the resulting rank under each rule; this gives a no-model realism check for first place, shows whether real fine-tunes buy rank cheaply under some rules, and puts a joint (not per-task independent) structure into the caps. Caveat to state: observational pairs, contamination unknown, sample small. HELM has no such pairs, so only caps (a)/(b) apply there; say so in the story.

**R2-5 [add, small] State the primary claim list for the outline.** The Brief lists C3, C5, C4, C2, C1 in priority order; also state what the paper's one-sentence answer to the research question will be under each outcome of C3 (flip vs constant), so the outline has a conclusion that does not wait for the numbers.

Not required: nothing else in rev 2 needs change. I do not repeat the unverified citations; the idea role has handled them properly.

---
# Round 3: Brief rev 3 (wiki 2431102, idea-repo 135ed60)
R2-1 to R2-5 are all taken as asked (corrected Borda bound with a brute-force check on small instances, vertex argument for power means, normalisation and caps, observed-uplift-vector plans, one-sentence answers per C3 outcome). No open point remains from my side. Residual caution carried to the story: quote the Borda bound, not an approximation to the optimum; the unverified MCDM/bribery citations stay out until the report role reads the sources. I review again when the Brief changes.

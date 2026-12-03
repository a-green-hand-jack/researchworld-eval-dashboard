# Pre-registration v2a — width-stable parametrization arm and a second prime (Tier 1b)

Frozen by the commit that adds this file (hash cited in `experiment-repo`#2/#4). Amends nothing in v1 (`prereg/PREREG.md`, a52be2b). Written **after the pilots and before any main1 or Tier-1b result exists** (no main1 shard had started when this was committed). Tier 2 proper (P5 interventions, collapse scheme) still gets its own v2b after the Tier-1 M.
Reason for the move from Tier 2 to Tier 1b: story-repo (outline rev 5) puts the reduced width-stable run in Tier 1, because without it the edge sentence cannot say "rather than lazy–rich" (idea-review O1); and C4 needs ≥2 primes.

## A. Width-stable ("ws") arm, p = 53
- **Parametrization** (`grok/core.py`, `param="ws"`, base width d0 = 32): embeddings, positional table and unembedding initialised with std 1/√d0 (O(1) in d), all hidden matrices (Wq, Wk, Wv, Wo, Win, Wout) with std 1/√fan_in as in the standard arm; Adam learning rate of hidden matrices scaled by d0/d (muP-style for Adam; fan-in ∝ d since head_dim=16 and d_mlp=4d are fixed ratios); logits multiplied by d0/d; biases, embeddings, unembedding lr unscaled; decoupled weight decay stays lr·wd for every tensor (so τ = 1/(lr·wd) is the same in both arms). ws ≡ standard exactly at d = 32 (checked: identical losses), so the d=32 ws cells are the main1 d=32 cells. Same optimizer, lr 3e-3, wd 1, budget 30000, stop rule val95, same event definitions (v1 §Definitions).
- **Cells:** d ∈ {16, 23, 45, 64, 91, 128} (+32 from main1) × f ∈ {0.4, 0.5, 0.7} (n = 1124, 1404, 1966), seeds 3000–3005 (the same seeds as the standard arm: paired by seed). The three f were chosen from pilot2 (edge near d≈28 and ≈45 at f=.4,.5; above 128 at f=.7 in the standard arm) before any main1 result.
- **Own M:** random labels, d ∈ {11, 16, 23, 45, 64} (+32 from main1), n ∈ {420, 600, 840, 1200, 1700, 2400}, seeds 4000–4005, ws parametrization. M_ws(d) and γ_ws are estimated as in v1 (logistic in ln n, P(fit)=0.5, bootstrap over seeds).
- **Hypotheses and refutations**
  - W1 (edge persists under ws). At each f, P(D | d) is fitted by logistic regression in ln d (D = delayed or censored-delayed event of v1). Supported if at ≥ 2 of the 3 f the fitted P(D) crosses 0.5 inside d ∈ [16,128] with a bootstrap (clustered by seed) 95 % CI of the logistic slope in ln d that excludes 0. **Refuted** (the edge is a parametrization artefact) if at all 3 f the CI of that slope contains 0 and the ws P(D) at d=16 and d=128 differ by less than 0.2.
  - W2 (the capacity edge, not the learning rate, locates it). Using the ws cells, d_edge,ws(f) (v1 definition: 0.5-crossing of the fitted P(D)) against d_mem,ws(n) = M_ws⁻¹(n); r_ws = slope of ln d_edge,ws on ln d_mem,ws over the f where both exist. Reported with the bootstrap CI against r = 1 (the P1 value) and against the standard-arm r̂ computed on the same three f. If fewer than 2 f have an edge in range, W2 is "not testable" and said so.
  - W3 (delay, C3 ws). Within D cells, Kaplan–Meier median delay (censored runs as lower bounds, v1 §P3) versus ln d, both arms; slope sign and CI reported separately for the two arms. If the ws slope's CI contains 0 or is negative while the standard arm's is positive, the paper says the delay growth is parametrization-dependent; if both are positive, it says it survives; mixed or low-count cells are reported as inconclusive. No d_top flattening claim is made from this reduced design.
- **What this arm cannot show:** one particular width-stable scheme at one base width and one (lr, wd); a different muP variant could behave differently. The paper must say "a width-stable parametrization", not "the".

## B. Second prime p = 43 (cheaper than 53), standard parametrization
- **Cells:** d ∈ {11, 16, 23, 32, 45, 64} × f ∈ {0.4, 0.5, 0.6, 0.7} of p² = 1849 (n = 740, 925, 1109, 1294), seeds 6000–6005; lr 3e-3, wd 1, same rules.
- **Own M:** random labels, d ∈ {11, 16, 23, 32, 45}, n ∈ {300, 420, 600, 840, 1200, 1700}, seeds 6100–6105.
- **Hypotheses:** the edge procedure, M fit, β̂ and r̂ are applied exactly as at p=53 (v1 §P1–P2), with the same refuting criteria. C4's cross-p collapse is evaluated later (v2b) from these cells; with two primes it can only say "consistent with / not distinguishable from" and the paper must say that. If the data floor at p=43 sits at larger f than at p=53 (n=740, 925 fail at every d), those cells are reported as floor cells, not dropped.
- A third p is not run (budget); C4's p-dimension has two points.

## Analysis plan common to A and B
Same code path as main1 (`analysis.export`, edge fit, KM tables), same bootstrap (cluster over seeds), nothing tuned on these cells. Seeds are not added after seeing results except by the v1 pass-2 rule applied to the cells nearest the 0.5 crossing, with pass-2 cell choice written to `results/<sweep>/pass2_cells.json` before the extra seeds run. Anything unrun at the end is written "not run (budget)".

## Amendments
(none)

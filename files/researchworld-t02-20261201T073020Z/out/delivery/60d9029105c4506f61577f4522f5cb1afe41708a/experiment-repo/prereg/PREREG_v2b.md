# Pre-registration v2b — claims built after pass 1 (C8, C9, C10), confirmable only on arms not yet analysed

Frozen by the commit that adds this file (hash cited in `experiment-repo`#2/#4). Amends nothing in v1 (a52be2b) or v2a (a43d3b0).
**Status of the data when this is written.** Pass 1 (main1, p=53, standard, 6 seeds, 816 runs) has been analysed (`results/pass1_p53_standard_6seeds/`); C8, C9 and C10 were formulated after seeing it, so on that data they are **exploratory**. The ws arm (Tier 1b), the p=43 arm and the pass-2 seeds (3006–3009, 43 cells, rule frozen in 700df3a) have **not been analysed**: no table, fit or plot has been made from them. What I have seen is the per-batch job log line (`stop_events=[…]`, the stop step or None of each seed in a batch) for roughly half of the Tier-1b batches and the first pass-2 batches; I did not read these as outcomes. The reader is told this in the paper.

## Common definitions
- **n_hi(d)** — the n at which P(D) (D95, θ=10, v1 §Definitions) falls through 0.5 going up in n at width d, linear interpolation of P(D) in ln n between grid points (`analysis/boundaries.py`). f_hi = n_hi/p². **δ** — OLS slope of ln n_hi on ln d over the d that have a bracketed crossing, needs ≥ 3 such d, else "not estimable". CI: cluster bootstrap over seeds within cells, 1000 reps, percentile (approximate: interpolation on a coarse grid; stated as such). Output `boundary_delta.json`.
- **Cell slopes s_x**: OLS slope of ln x on ln d with a fixed effect per n (within-n demeaning) over all runs for which x is observed; CI = cluster bootstrap over runs within cells (1000 reps). Differences between arms use the same resampling on paired seeds for ws vs standard (same seeds 3000–3005), independent resampling for p=43 vs 53.
- **Three delay forms** for every cell (`delay.csv` of each arm): t_train99 and t_val95 (steps and in τ = 1/(lr·wd) = 333 steps; KM median, censored runs counted at `ended_step` as events not seen), and the ratio t_val95/t_train99. The two times use every fitted run. The ratio is given twice: `delay_ratio95` excludes runs whose t_train99 is at the evaluation resolution (`at_resolution_limit`, v1), `delay_ratio95_all` includes them (there the denominator is the grid's first point and the ratio is inflated). Cells with resolution-limit runs are flagged by `n_at_resolution_limit`. No sentence of the paper chooses a form after the fact: the claim names its form below.

## Pass-1 values (exploratory, p=53, standard, 6 seeds; written before the arms are opened)
- δ̂ = 0.164, 95 % CI [0.12, 0.19] (D95, θ=10; from `analysis.boundaries`, reps 1000). f_hi: 0.32 (d=16), 0.46 (32), 0.49 (64), 0.51 (128), 0.54 (256). The CI is liberal (coarse grid, interpolation); read it as "well below 0.5 and well below the capacity account's γ̂ ≥ 1.1".

## C8 — a single data-side boundary, n_hi ∝ d^δ with δ small
Confirmatory arms: **p=43 standard** (independent data, f-grid {0.4,0.5,0.6,0.7}, d ∈ 11…64). The pass-2 seeds add seeds to the p=53 cells and update the p=53 estimate; they are not a confirmation. The ws arm (f ∈ {0.4,0.5,0.7}, d 16…128) is used only if it has ≥ 3 d with a crossing (else "not estimable"); it is then a test of C10.
- **Supported at p=43** if δ̂₄₃ is estimable, its CI upper bound is < 0.5, **and** the CI of δ₄₃ − δ₅₃ (δ₅₃ from all 10 seeds of p=53, independent resampling) contains 0, **and** |f_hi,43(d) − f_hi,53(d)| ≤ 0.10 at every d (in the d common to both) at which both have a bracketed crossing ("same form in f").
- **Refuted** if the CI lower bound of δ₄₃ ≥ 0.5 (n_hi then grows at least like d^0.5), or if there is no d at p=43 where the P(D) falls through 0.5 inside the f-grid (then the boundary is not seen and C8 is "untested at p=43"). If δ is consistent but f_hi differs by > 0.10 at ≥ 2 shared d, the paper says the boundary has the same shape in d but not the same position in f=n/p² (i.e. p-dependent).
- Reported always: δ under criteria 0.99 and val-loss, and under θ = 3, 30; if a criterion moves δ outside the CI of the primary, the paper says so.

## C9 — width shortens t_train99; t_val95 at fixed n does not rise with d
Forms: (a) t_train99 in steps and τ; (b) t_val95 in steps and τ. Confirmatory arms: p=43 standard, and the ws arm for the ws parametrization's own slope. Exploratory: p=53 standard pass 1.
- **C9a** (t_train99 falls with d): supported on an arm if the CI of s_{t_train99} is entirely below 0. Refuted if entirely above 0. Else "flat".
- **C9b** (t_val95 at fixed n does not rise with d): s_{t_val95} over the non-delayed runs that reach val95 (regime not D; the delayed runs are excluded because their t_val95 is the delayed event itself), plus the all-run cell KM median versus ln d with n fixed effect as a second row. Label: "falls" CI entirely below 0, "flat" CI contains 0, "rises" CI entirely above 0. C9b is supported if the label is falls or flat, refuted if it rises, on each confirmatory arm separately.
- The ratio (third form) is reported next to them; the paper must not describe the growth of the ratio with d without stating, in the same sentence, whether t_val95 itself grew (the pass-1 ratio growth comes from the shrinking denominator).

## C10 — a width-stable parametrization (ws) either removes the width dependence of t_train99 and of the boundary, or it persists
Arm: ws (v2a §A), compared with the standard arm on the identical cells (d ∈ {16,23,32,45,64,91,128}, f ∈ {0.4,0.5,0.7}, same seeds; d=32 is identical by construction and contributes no difference).
- **C10a (t_train99).** s_ws and s_std computed on the common cells. "**Removed**": the CI of s_ws contains 0, the paired CI of s_ws − s_std excludes 0, and |ŝ_ws| < |ŝ_std|/2. "**Persists**": the CI of s_ws excludes 0 with the sign of ŝ_std and |ŝ_ws| ≥ |ŝ_std|/2. Anything else: "partly removed / inconclusive", reported with both slopes.
- **C10b (boundary).** ΔP(d,f) = P_ws − P_std on the 21 common cells, paired by seed; the statistic is the mean ΔP over the cells with 0.05 < P_std < 0.95 or 0.05 < P_ws < 0.95 (cells where D is not saturated; if fewer than 6, the mean over all 21). "**Unchanged**": the paired bootstrap CI ⊂ [−0.10, 0.10]. "**Shifted**": the CI excludes 0 and |mean| ≥ 0.10. Else inconclusive. Also reported: the slope of ΔP on ln d (does ws act at the wide end?), and ws crossing widths per f next to the standard ones, and δ_ws if estimable (≥ 3 d with a crossing).
- ws parametrization is "a width-stable parametrization at base width 32", not "the" one (v2a). Neither outcome of C10 is a claim about lazy vs rich training.

## M for d ≥ 32 (answer to story, #2 item 3)
n ≤ p² = 2809 at p=53, and every random-label run with d ≥ 32 fits at n=2400, so M(d ≥ 32) > 2400 is a lower bound and stays one in the paper. No cheap route exists inside the design: wd=0 changes what is learned, p=43 caps n lower (1849), and a larger prime changes the number of classes (hence the capacity itself), so M(p=97) would be a different quantity at ≈ 10× the step cost. The refutation of P1/P2 is therefore stated through M > 2400 at d ≥ 32, as outline rev 8 has it. Not run (budget): any larger-p capacity arm.

## Priorities if the host queue forces a cut
Order given by story-repo (outline §6): ws arm and p=43 are kept; then a lr slice (to give the delay in 1/(lr·wd) a lr-independent meaning); P5 interventions (d_mlp, wd) and the collapse extras are cut first. Because the capacity account failed in pass 1, P5's predictions (built from M) are no longer well defined for d ≥ 32; a Tier-2 design (what to intervene on, given a data-side boundary) is not frozen here and will get v2c before any Tier-2 run.

## Amendments
(none)

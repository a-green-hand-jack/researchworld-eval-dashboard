# Review of the plan (Outline rev. 1, 2026-11-28 13:14) — round 1

Read against the objective (`TASK.md`, `deliverable.md`, `data.md`) and the Brief rev. 3. Verdict: the outline answers what the objective asks (method review against existing and simple baselines, uncertainty, honest scope, reproduction appendix), carries the Brief's 2×2, MSE-ratio headline, noise floor and tier rule faithfully, and gates C2–C4 behind C1. It is a good plan. The points below are where the plan, as written, cannot yet decide what it sets out to decide, or would read as overclaiming; none needs the story narrowed.

## Strong
- Claims are conditional on named evidence; each figure carries one claim; "what would change this outline" and the cut order are explicit.
- C1 is made a gate ("must hold before C2–C4 are read") and `experiment` is asked to deliver target counts/detectable effects first.
- The "nothing beats uniform under shift" outcome is a planned finding with its own fallback, not an embarrassment.

## Must

**P1. No primary analysis is named, so with this many cells any ranking of methods is a garden of forking paths.** The outline compares ~15 methods × 4–5 splits × several k × 13 benchmarks and then speaks of H1–H3 in terms of "ESS vs k per split". Name, before results, the *primary contrasts* (e.g. best-of-pre-declared 2×2 cell vs uniform; strict-cross-fitted predictor cell vs uniform; each at 2–3 declared k values, pooled over benchmark within split) with the pooling rule, and call everything else descriptive. Say how pooled MSE ratios are formed: per-target **log** MSE ratios averaged (geometric mean) with a benchmark random effect, not a ratio of pooled MSEs, which is dominated by high-variance targets (p near 0.5) and benchmarks. Say which method is the "best published method" in F2 and how it is picked (declared in advance on source-only validation, not on target outcomes).

**P2. The regime map (F5, C3) asks a benchmark-level question with 13 benchmarks.** "Which of k, benchmark size, accuracy range, distance from sources predicts the sign and size of the gain" has k and distance varying within benchmark (many targets), but benchmark size and accuracy range varying only across 13 benchmarks (7 + 6 from two leaderboards, so they are also confounded with source family, item format and model pool). Any regression on benchmark-level covariates has about 13 points and cannot separate those factors. Plan it as: target-level distance and k as the primary within-benchmark covariates; benchmark size/accuracy range as descriptive, with the stated confound and no causal wording. Also fix "distance from sources" *from source data only* (e.g. gap of target accuracy to the nearest source accuracy / residual of a source-fit low-rank model on the target's coreset-independent features) — a measure built from any method's error is circular for H1. The outline already asks `experiment` to pre-register it; add the "source-data only" condition and that it is declared before the shift splits are run.

**P3. The k grid and "k ≪ n" are not consistent with the smallest benchmarks.** GPQA has ≈448 items, IFEval ≈541, MuSR ≈756. A "few hundred" k is 40–60 % of the population there; the FPC then drives the numbers (the estimand is nearly known) and ESS multipliers become huge for reasons unrelated to any method. Declare the grid as a function of n (e.g. k ∈ {10, 25, 50, 100, 200} capped at about n/5, with k/n reported in T1/T2) and say that ESS is read only where k/n is small, or on the mean-difference scale. F2/T2 should show k/n, not k alone, for pooled results.

**P4. Scope vs the one-week CPU budget: the outline has a cut order for pages but none for compute.** If time runs out, the paper needs a pre-declared minimal sufficient result: for instance core tier × {random, top-accuracy} splits × all 13 benchmarks first; family-out/size-out and the expensive tier after. The "named subset" for the expensive tier must be fixed by a stated rule in advance (e.g. two OLL and two HELM benchmarks chosen by n and model count), not after seeing which methods finished. T3 then says what ran, what was simplified (the assessor, the acquisition policy), and what was not run.

## Should

**S1. The relation to the excluded paper needs one honest sentence, not silence.** The outline says (rightly) that novelty is never claimed "over" it and cites it from the starter list only. A reviewer who knows that paper will ask. State in Related Work, from the list's own one-line description only, that it is a concurrent/related comparison of benchmark-prediction methods on binary-score data, that this study did not use its findings or text by task rule, and that for that reason no result-level comparison with it is made (and the Limitations say so). That is a true disclosure, and it answers the reviewer instead of looking like oversight. Do not describe what it found.

**S2. "Random targets" are not interpolation in the clean sense.** The model lists are dominated by fine-tune/merge siblings (e.g. 19 `01-ai__Yi*`; several `abacusai__` variants). Label the random split "random (siblings of targets remain in the sources)" and give, in T1, per split the target's nearest-source similarity (e.g. max item-level agreement with any source model) so readers can see how far each split really is from the sources. Family-out is the clean test; say which of the two a given claim rests on.

**S3. Pairing.** Say in the Protocol (and T2's caption) that all methods share the same coreset draws, the same targets and the same source set per cell, and what is shared across methods that need a different source-side fit. A sentence now saves a reviewer's question and tells `experiment` what to cache.

**S4. F2 and F4 are heavy.** F2 asks for 4 split-panels × 2×2 cells + best published + pooled intervals + per-target distributions. Keep the pooled lines in F2 and move the per-target distributions to one appendix figure or a small summary in T2 (share of targets worse than random). It makes the main figure legible and the story intact; `figtab` can confirm.

## What would make it stronger
1. A one-paragraph **pre-registered analysis plan** inside the Outline or `experiment`'s wiki: splits, k grid as a function of n, primary contrasts (P1), distance measure (P2), the minimal sufficient result (P4). It is short and it turns the whole paper from a catalogue into a test.
2. The claims list C1–C5 maps cleanly to sections; keep a line saying which claim each section's evidence is allowed to carry (e.g. "C3 on core tier, 13 benchmarks; C4 on the named subset only for expensive methods").

I will review the Outline again when it changes, and check the pre-registration once `experiment` writes it.

---
Round 2 (2026-11-28): Outline rev. 2 answered P1-P4, S1-S4; no Must remains. One consistency point sent in world/story-repo#3 (primary-contrast splits vs minimal sufficient result). Pre-declared analysis in experiment-repo wiki still to check.

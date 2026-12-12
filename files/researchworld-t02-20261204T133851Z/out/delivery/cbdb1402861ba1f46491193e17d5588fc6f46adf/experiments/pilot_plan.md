# Disjoint calibration rule (written before pilot)

At reference width 64, p=31, 480 randomly selected ordered training pairs out of 961, evaluate each combination in the fixed priority order below, using the same three calibration split/initialization blocks (`pilot-0` to `pilot-2`, seed namespace `pilot`). Native, full batch, float32, AdamW (β₁=.9, β₂=.98, ε=1e−8) with decay on all weights. No biases or additional regularizers. H=20,000 updates, evaluate on the grid {0,50,…,20,000}. Pilot candidates will all be reported; choose the first candidate with at least two of three blocks attaining both sustained milestones and showing an onset gap of ≥500 updates. Fit/generalization thresholds are 99%/95%, with three consecutive evaluations required. If none qualifies, predeclare an amendment before additional reference-width pilots; do not choose from confirmation trajectories. Transfer uses the same recipe (no p-specific tuning). An independent width-256 timing-only job uses calibration data and must not inspect/result in any scored wider trajectory; its scores are not used for recipe selection.

| Priority | Learning rate | Decay |
|---|---:|---:|
| 1 | .01 | 1 |
| 2 | .01 | .1 |
| 3 | .003 | 1 |
| 4 | .003 | .1 |

Prespecification inherited from Brief and Outline: primary contrast is 64→256 on native and scaled readout, and only these paired blocks enter P1/P2 sign tests. Width ladder includes 32 and 128, neither used for selecting the recipe. Candidate confirmation horizon H=20,000 and focal matched extension to 2H if at least one focal arm has more than one quarter unobserved held-out clocks, conditional on timed resources; retain H analysis regardless. Confirmation split and initialization seed namespace is disjoint from calibration. Block count, exact arms, controls and any implementation changes are specified before first confirmation run.

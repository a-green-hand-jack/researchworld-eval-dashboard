# Analysis handoff: native width and timing intervention at 24,000 updates

**Scientific setting:** frozen `protocols/confirmation.json`, primary width 256 minus 64, 96 independent paired split/initialization blocks, p=31, 480/961 ordered training pairs, full-batch AdamW with LR 0.01 and decay 1.0, administrative cap H=24,000. Complete follow-up for all planned native and stage arms. These are confirmation results, not calibration. `results/summary.json`, `results/contrasts.csv`, and `results/cases.csv` are authoritative; intervals below round the unrounded values. Pointwise 95% paired-block percentile bootstrap unless otherwise noted.

| Native estimand | Width 256 − 64 | 95% CI |
|---|---:|---:|
| Fit clock F (updates) | −30.8 | [−31.5, −30.3] |
| Held-out clock G (updates) | −4,068.6 | [−5,978.1, −2,199.0] |
| Signed restricted gap D (updates) | −4,037.8 | [−5,947.8, −2,168.4] |
| ΔF + ΔG (updates) | −4,099.5 | [−6,008.9, −2,229.8] |
| ΔF − ΔG (updates) | +4,037.8 | [+2,168.4, +5,947.8] |
| Completed delay by H (percentage points) | +19.8 | [+8.3, +31.3] |

The 64/256 arms had 63/82 completed delays and 33/14 fit-only paths, respectively (n=96 each); both-without-delay, held-only, neither and numeric failure were all zero. All fitted; joint both-clock coverage was 54/96 (56.25%), with both held-out clocks capped in five paired histories. The discordances were 28 wider-only and 9 narrower-only. The conservative exact interval from the two discordant cells is [+1.0, +36.9] pp. The absolute-only 200-update delay minimum produces the same risk contrast and CI here. Across widths 32/64/128/256 the qualifying-delay counts were 35/63/77/82 of 96 each.

**Supported:** wider networks fit earlier, but held-out passage shifted much more on the restricted update clock and the signed restricted gap **contracted**, the opposite of the early-only explanation's predicted expansion. This is a directional, finite-horizon result, not a conditional-on-completing mean or an uncapped acquisition time. A higher fraction completed the delay despite a shorter restricted gap. The directional held-out estimate survives the paired t interval [−5,999.3, −2,138.0]; the predeclared ±2,193.75-update margin classification is not robust to interval construction (bootstrap upper bound is only about 5 updates beyond the negative boundary; the t upper bound is inside it). Low joint coverage precludes the registered high-coverage timing interpretation regardless. The prespecified both-arm 48,000-update replay was triggered, not selected on an effect estimate. It is distinct from the primary analysis.

**Sensitivity and sharpness:** with 98%/90% thresholds, all 96 primary pairs show both events and the restricted held-out effect remains negative (−2,514.5 updates, CI [−3,262.7, −1,824.6]), while the completed-delay fraction has reached its ceiling for both widths. With 100%/99%, no pair has both clocks across both arms, and the small near-zero restricted contrast cannot establish equivalence. The 20-update cadence keeps the direction but reduces joint coverage to 50/96. In the 64 and 256 arms, the median first persistent 50%-to-95% rise times *among observed 95% passers* were 10,370 (63) and 8,425 updates (82); 62/63 and 82/82 later dipped below 95%, respectively. These are delayed behavioral passages, not evidence of an abrupt or permanent transition.

**Intervention (separate 96 starts):** all 96 narrow histories were eligible, gates at 70–80 updates, no numerical failures. Early addition shortens the restricted fit clock by 30.7 updates (95% CI [−31.3, −30.2]) relative to the narrow initialization. Starting from identical fitted histories copied at the gate, late addition moved the restricted *post-gate* held-out clock by −9,570.3 updates (95% CI [−11,091.5, −8,019.8], paired t [−11,132.9, −8,007.8]) versus the sham, over L=24,000 additional updates. Sham/late-add passage occurred in 65/95 of 96 each, joint 64/96. The standard ±2,176.25-update late margin and high coverage condition are not met for equivalence; the measured restricted speedup is large even with the caps. Exact insertion logit equality and sham continuation succeeded in every history; all 96 added blocks cleared the activity threshold. At shams' passage/cap the median input movement was 54.98 in Frobenius norm, and removing the added block increased held-out mean cross-entropy by a median 3.289 nats across branches (all 96 increases). This falsifies the restricted-budget prediction that width access only matters for fit *for this intervention*. It does not demonstrate latent-circuit formation, mediation of the native-width effect, or a common-outcome early-by-late interaction.

## Scope checks (all at 24,000 updates)

Independent blocks are paired within each contrast, all realized follow-up is complete, and none failed numerically. The three p=31 checks use the first 32 primary block IDs; grouped sampling changes the actual pairs while matching the 480-pair count. The p=23 check uses separate IDs, 264/529 train pairs, and no recipe recalibration. Results are separated by recipe, not pooled.

| Scope, width 256 − 64 | Fit clock F (updates, 95% CI) | Restricted held-out clock G (updates, 95% CI) | 95%-passage counts 64, 256; joint |
|---|---:|---:|---:|
| Shuffled targets, p=31, n=32 | −30.6 [−31.6, −30.0] | Not evaluated | Not applicable |
| Grouped swaps, p=31, n=32 | −31.9 [−33.4, −30.6] | +455.9 [−76.9, +1,444.7] | 1, 1; 0 |
| Zero decay, p=31, n=32 | −24.7 [−26.6, −23.1] | 0, both capped in all 32 | 0, 0; 0 |
| Untuned p=23, n=24 | −24.6 [−27.1, −22.1] | 0, both capped in all 24 | 0, 0; 0 |

- **Arbitrary targets:** fit speedup survives label permutation, with both shuffled arms fitting all 32 runs; this supports the arbitrary-fit prediction, not the early-only explanation of the true-label held-out shift. In the paired comparison of width effects on these same blocks, the shuffled-minus-true fit contrast is +0.3 updates [−0.9, +1.6]; do not call this formal equivalence.
- **Swap topology:** under the grouped split, every off-diagonal held-out pair's reverse is also held out. There were 466 such off-diagonal pairs plus 15 diagonals in each block (zero reverse-seen pairs). One qualifying run per width, in different blocks. In the matched first-32-block subset, the grouped-minus-ordered contrast of restricted G width effects was +5,989.1 updates [2,721.2, 9,146.3]. Thus the primary direction did not carry over at this threshold/horizon; no inference of timing equivalence or evidence that reverse availability alone mediates the ordered-split effect. Grouped terminal mean held-out accuracies for widths 64 and 256 were 78.5% and 83.1% (descriptive), so rarely crossing 95% does not mean the learning curves were identical.
- **Zero decay and smaller prime:** no 95% passages in either arm by H, so identical restricted G values are the administrative cap, not a null about eventual timing. The matched zero-minus-positive-decay contrast of restricted G width effects was +5,533.1 [2,284.0, 8,703.1] updates on the first 32 main blocks. The no-decay and small-prime signed gap widens arithmetically (earlier F, jointly capped G), with no observed completed delays in either arm. At the untuned smaller prime, mean terminal held-out accuracy was 71.7% at width 64 and 75.9% at width 256; the p=31 high-passage recipe does not transfer at the registered criterion and budget.

## Triggered 48,000-update native replay (secondary)

Same 96 p=31 ordered-pair blocks, same native widths 64/256 and reference AdamW recipe. The reducer's `waves.extension.prefix_audit` verifies identical split hashes, matching original arm paths on all 96 blocks, and exact checkpoint-row equality through H on **192 paths / 460,992 checkpoint rows**. This is a rerun of the same ledgers, not independent evidence or a replacement primary. All 96 pairs have full follow-up and zero numerical failures at the longer horizon.

| Estimand: width 256 − 64 | At H=24,000, primary | At 2H=48,000, secondary |
|---|---:|---:|
| F (updates) | −30.8 [−31.5, −30.3] | −30.8 [−31.5, −30.3] |
| G (updates) | −4,068.6 [−5,978.1, −2,199.0] | −7,525.8 [−11,491.3, −3,695.6] |
| D (updates) | −4,037.8 [−5,947.8, −2,168.4] | −7,495.0 [−11,460.2, −3,665.2] |
| Completed risk (pp, conservative exact CI) | +19.8 [+1.0, +36.9] | +10.4 [−4.5, +24.3] |

At 2H there were 79/89 held-out confirmations (all qualifying completions) at widths 64/256, respectively; the other 17/7 paths were fit-only. This adds 16/7 previously unobserved confirmations; all fitted by H. Joint coverage rises from 54/96 to 74/96, and jointly capped G pairs fall from 5 to 2. The held-out speedup and gap contraction persist on the longer restricted clock; both percentile and paired t intervals for restricted ∆G lie below the negative native margin at 2H, but joint coverage (77.1%) remains below 90% and neither analysis identifies eventual passage means. The two 2H dominance contrasts have opposite signs (∆F+∆G negative, ∆F−∆G positive), again supporting held-out-speedup dominance for these restricted means.

The wider-minus-narrower completion-risk point estimate is smaller at 2H, as the narrow arm accrues more additional completions. At 2H discordance is 15 wider-only vs 5 narrower-only; the 95% paired bootstrap interval is [+2.1, +19.8] pp while the conservative exact-cell interval includes zero. Use that distinction rather than declaring the completion advantage decisive at both horizons. The response of these different endpoints to a longer cap is not paradoxical: extending the cap raises the contribution of trajectories still awaiting passage to restricted G even as more such trajectories complete the incidence criterion.

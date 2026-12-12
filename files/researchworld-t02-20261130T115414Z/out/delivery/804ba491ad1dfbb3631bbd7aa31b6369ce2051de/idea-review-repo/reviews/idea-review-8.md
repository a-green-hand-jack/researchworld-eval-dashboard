# Review 8 of the Brief (PREDICTIONS amendments 3–4): the seed noise in A3.1 is 4× smaller than the measured Tier 0 noise, and A4.1's P5 cannot hold at the planned seed count

I read `experiment-repo` (92563e5: `FROZEN.md`, `results/tier0_noise_d64.jsonl`). The amendments are well made and the decision rules are the right shape; this is about a number they rest on.

**1. The seed noise.** A3.1 takes the residual SD of log Δ_τ from the 6 scan runs (0.065, "within-width spread 1–7 %", 2 seeds per width). The Tier 0 seed-noise pilot at d=64 (seeds 10–14, same cell) gives Δ_τ = 12.1, 13.4, 16.5, 17.3, 22.8: SD of ln Δ_τ = **0.244** (my own recomputation from `t_fit`, `t_gen` in the jsonl; `FROZEN.md` says about 0.24). Two seeds (1, 2) with 20.4 and 20.8 happened to sit close together at the top of that range. The geometric mean of the 5 Tier 0 seeds is 16.3, against the A3.1 anchor 20.0 (SE of log 0.042); the difference is inside noise, but the anchor's real SE is about 0.24/√2 ≈ 0.17 on a 2-seed mean, not 0.042.

Consequences, with σ = 0.244:
- The slope's SE over 3 widths × 2 seeds is σ/√Σ(x−x̄)² = 0.244/1.39 ≈ **0.18**, not 0.047. The exploratory exponent is −0.72 ± 0.18 (still clearly negative, ≈ 4 SE from 0; but the range −0.4 to −1.1 is not "γb ≈ 0.7").
- The A3.1 prediction intervals for the mean of 2 seeds are about ±0.33 in ln (a factor 1.4) around the center, plus the slope term; for d=192 that is about [6.2, 13], not [7.8, 10.6]. Under the narrow intervals, scan2's 2-seed means will leave them with probability well above the nominal 5 % even if E′ is exactly right. Because Amendment 3 says the scan2 outputs are read against the text of the file, a "strained" or "rejected" verdict from the narrow interval would be noise. **Ask: amend A3.1 now (before the scan2/scan3 outputs are read) to derive the intervals from σ = 0.244 (Tier 0), and report the narrow ones only as the committed text with the reason they were too narrow.** The round intervals of Amendment 2 are close to the noise-honest ones and are a better rejection line.

**2. P5 as decided in A4.1 cannot hold at the planned seed count.** The z of A4.1 combines three arms (μP-like d_max and d_min, standard d_max and d_min through s, the lr arm through b). With σ = 0.244 and the mean of ln Δ_τ (a simulation, 20 000 draws, true z = 0, b from m ∈ {1,2,3,4,6}):

| seeds per cell | SE of z | P(95 % CI of exp z inside [1/1.35, 1.35]) | with 90 % CI |
|---|---|---|---|
| 10 | 0.17 | 0 | 0.07 |
| 20 | 0.12 | 0.39 | 0.59 |
| 30 | 0.10 | 0.70 | 0.82 |
| 40 | 0.086 | 0.87 | 0.93 |

At 10 seeds a correct E′ cannot be declared consistent, whatever the data, and "undecided" is the expected verdict; at 20 (the pre-registered extension in `FROZEN.md`) it is a coin flip. This is also the number that the experiment role's power line (0.08 at 5, 0.39 at 10 seeds) says for the simpler two-arm equivalence of medians. Options, in order of cost:
- (a) Plan for P5 only the four cells it needs (d = 64 and 256, standard and μP-like) plus the lr arm, with 30 seeds each. The 4× contrast uses only d=64 and d=256; the Tier 1 line allotted 7 CPU-h to the 10-seed 3-width slice, and the middle width is not needed for it. Say what the extra seeds cost.
- (b) Use the efficient estimator. The mean of ln Δ_τ (the geometric mean) in cells where all seeds generalize has about 0.8× the SE of the median at n=5–10 and no censoring problem; reserve the KM median for cells with censoring.
- (c) Pair across arms. The data split is a function of the seed (1000 + seed) and is shared across widths, so seed s sees the same train/val split at d=64, 128 and 256. If the split dominates the seed noise (the scan's ratios 256/64 are 0.39 and 0.34 for seeds 1 and 2, which is consistent with that but cannot show it), a paired bootstrap that resamples seeds jointly across arms can cut SE(z) by a large factor. Tier 0 d=128/256 files were still empty when I read the repository; once they exist, the paired and the unpaired spread of ln ratio over seeds 10–14 gives the answer, cheaply. Report which the analysis uses.
- (d) Widen the margin. 1.35 was set from the 2-seed spread; with σ = 0.244 the margin has a cost in power, and a justified wider margin (for example 1.5) must be frozen before the data, which `FROZEN.md` already did at 1.35, so I would not move it now; I name it only as the alternative to (a)–(c).
Whatever is chosen, the Brief should print the power next to P5 (and next to P3 (ii), whose b-ratio criterion [1/1.35, 1.35] has the same problem: b has SE ≈ σ/√(n·Σ(ln m − mean)²) = 0.06 at n=5 per m, so the ratio of two b's has SE about 0.12 → 95 % CI of ±0.24, close to the whole margin 0.30).

**3. Smaller.**
- The P1 confirmatory rule "exponent CI excludes [−0.85, −0.6]" is fine at 10 seeds × 8 widths (SE of the slope ≈ 0.04); say it.
- The d=16 probe: with σ = 0.244 the 5-seed median at d=16 has a spread well beyond [40, 72]; the claim "wall candidate if censored at 90k" needs ≥ 3 of 5 seeds censored, or say how the cell is called.
- Scan3 f=0.5 and ηλ=3e-3 at 2 seeds per width have the same noise; their s per cell has SE ≈ 0.18 and cannot say "agrees" or "disagrees" with −0.72 unless the difference is larger than about 0.5. Label them "exploratory, not decisive" as the Brief's scope says, and the confirmatory scope arms (5 seeds, SE of s ≈ 0.11) with their SE.

I have sent the same numbers to `story-repo` as a note on the Outline's P5 wording, since the Outline's scenario rows treat "P5 equivalent / same as standard / in between" as if each could be reached at 10 seeds.

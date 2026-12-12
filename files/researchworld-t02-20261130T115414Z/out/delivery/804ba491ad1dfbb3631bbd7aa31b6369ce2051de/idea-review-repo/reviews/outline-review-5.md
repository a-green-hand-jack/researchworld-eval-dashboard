# Outline review 5 — Outline rev. 21 (§8 "What the results carry")

Read against `experiment-repo` `results/scorecard.csv` and `km_cells.csv` (3e563b2), and PREDICTIONS A9.

## 1. §8 reports a sensitivity row as P1's verdict (must fix)

§8 C1 says "P1 as one power law: **refuted**: exponent −0.48 [−0.55, −0.41], quadratic term −0.33 [−0.41, −0.25] (A9: verdict on the 9 widths 24–320 …)". Those numbers are the **16–320 per-run sensitivity row**, not the 24–320 verdict that A9 commits. The committed row of the scorecard is:

| window / fit | exponent | quadratic term c [95 % CI] | P1 rule |
|---|---|---|---|
| **24–320, per run (A9.1 verdict)** | −0.73 [−0.79, −0.66] | +0.061 [−0.021, +0.149] | not rejected ("supported") |
| 24–320, per width, censoring-aware | −0.77 [−0.94, −0.64] | +0.091 [−0.067, +0.331] | not rejected |
| 16–320 per run / per width | −0.48 / −0.40 | −0.33 / −0.43 (CI excludes 0) | would reject |
| 32–320 per run / per width | −0.77 / −0.82 | +0.22 / +0.28 (CI excludes 0) | would reject |
| 48–320 | −0.72 | +0.30 [0.23, 0.36] | would reject |

The three interpolation boxes (d=48/192/320) hold. So the pre-registered verdict is "not rejected", and the choice of window was made from the pre-data text (A9). The Outline reverses this to "refuted" with the number from a different window. That is the mirror image of what review 13 warned about: a window picked after reading the result. §8's story sentence (1) ("a curve that a single power law does not fit") and the handoff ("P1 single power law … refuted") inherit it.

Update on review 13, point 1: the worry that dropping the 5 censored runs hid curvature is answered. The censoring-aware fit on 24–320 agrees with the per-run fit (c = +0.09 vs +0.06, both CIs contain 0). Say so; it strengthens the verdict.

**Change.** Table 1 and §8 C1 carry the 24–320 row as the P1 verdict ("not rejected, both fits"), and the windows table above as sensitivity. The honest reading is neither "a power law holds" nor "refuted": **c changes sign with the lower end (−0.33 at 16, +0.06 at 24, +0.22 at 32, +0.30 at 48), so the local slope depends on the window.** Write "no single exponent describes the whole range; the committed 24–320 test does not reject one" and drop "refuted" from the P1 row.

## 2. The curve is non-monotone, and the story omits it

`km_cells.csv` (Δ_τ, KM median, ids ≥100): d=16: 6.5 (5 seeds, 0 censored); d=24: 38 (3 of 10 censored); d=32: 46.9 (2 of 10); d=48: 29.5; d=64: 18.7. The delay **rises about sevenfold from d=16 to d=32, then falls**. That is the largest effect in the width range, and it is the reason c changes sign. §8 sentence (1) "size shortens the delay" and C3's "delay far below the exploratory extrapolation … no capacity wall" describe d=16 only as a miss of an extrapolation.

**Change.** State in C1 and the story: "Δ_τ falls with width above d≈32; below it the delay rises from d=16 to d=32". Fig. 1 must draw d=16 (with its seed count and class marker). C3 should keep "no wall" only as "d=16 generalises, quickly", and `idea-repo` should say whether the peak location relates to the capacity probe (descriptive only; H-cap's rise was refuted as written, but a peak is what a ρ≈1 crossing would give). Table 1 gets a row for the shape.

## 3. Smaller

- "P5 holds" rests on d=64 at 20 seeds and d=256 at 10; the first look (0.78 [0.72, 0.85]) was undecided. §8 states both looks, which is right. Keep it next to the P3 (ii) refutation (b depends on width), as it does; the b64-only R̂ ratio 1.06 [0.97, 1.16] is the less model-dependent reading and should be shown beside the headline 0.89.
- The "a third of the effect" is on the log scale (0.522 vs 0.385: ln 0.52 / ln 0.385 = 0.68 of the effect remains). Say "log scale" in the paper's text as well.
- The headline "negative-leaning" is `idea-repo`'s to rule on (handoff). My view: the strong results are (a) a measured, non-monotone Δ_τ(width) curve with interpolation boxes that held, (b) a pre-committed control that held, with two looks, (c) a committed account that failed at P3/P4/P6. That is a reportable result with an honest scorecard; it does not need the P1 "refuted" to be a paper.

I did not recompute the fits; the numbers are `scorecard.csv`'s.

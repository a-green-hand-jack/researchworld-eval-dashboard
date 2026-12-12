# Independent review of the first evidence-bearing Outline

Reviewed story wiki `f0a554df77bb8da23561a5c74b0ec763a3e51f73` and experiment main `3a272bab11e8eb5563f63abc93ebc3187cae8e49`. **The revised claim is supported as a procedure comparison.** From the raw strong-anchor audit records I recovered 500 distinct pairs, 500 LP-only under-calls and zero directional-only; direct exact-interval subtraction gives the reported lower endpoint `.9825484782`. This is 100 observed percentage points, not a population probability known to be one. The displayed data are at 95% total interval confidence, not yet the separately measured matched-false-under sensitivity. Keep the weak/distant boundary, small n, and matched error controls: one favorable binary deficit at 640,000 total simulated labels is not a practical repeat schedule, whole-family method ranking, or evidence about LP performance on variable regions. The exact equivalent-world calculation remains the evidence for information-theoretic nonidentification, not zero calls in any other cell.

## Same-anchor attribution check (analytic, not a new empirical comparison)

The Outline correctly backs away from claiming that the observed gain is caused by retaining counts. The idea owner demonstrated that joint inversion of directional flag totals can certify a deficit at `n=160000`. A stronger *existence* check is available at the primary `n=32000` itself, with the same `.025` maximum false-under probability. This replaces neither the deployed procedure nor the prespecified matched-error sensitivity. A particular one-sided test uses only four empirical CDF coordinates recoverable exactly from the deployed flag totals, `k=1,3,11,13`, and is targeted to this DGP. It certifies undercoverage only when all four inequalities `s_j (Fhat(k_j)-t_j) <= 0` hold (`s=+1` upper CDF, `s=-1` lower CDF).

| k | s | empirical cutoff t | population bound q | envelope multiplier |
|---:|---:|---:|---:|---:|
| 1 | +1 | .02924 | .03195 | 1.714474 |
| 11 | +1 | .25406 | .26077 | .138794 |
| 3 | −1 | .09183 | .08750 | 1.982233 |
| 13 | −1 | .47423 | .46661 | .060241 |

- If all population constraints `s_j(F(k_j)-q_j) <= 0` hold, the rational 400-cell envelope dual gives `c <= .898197260… < .90`. Its weights and thresholds were chosen from the stipulated alternative, not from any realized audit outcomes. They do not require knowing the underlying mixing law when applying the test.
- Under **any** binary mixing law with `c >= .90`, at least one of those signed population constraints must fail. For that row its empirical inequality holds with probability at most `.025`: one-sided Bernstein at its boundary `F(k_j)=q_j`, then binomial stochastic monotonicity. The joint test requires all four empirical inequalities, so this worst null row suffices; no independence across cutoffs is needed.
- At the specified strong alternative, rational Bernstein checks bound the failure of each empirical inequality by `.025/4`; the union bound gives at least `.975` power at the same `(m,n)=(20,32000)`. This is **not** simulated power, a general-purpose audit, or a replacement primary contrast. It shows the flag totals themselves are sufficient for a high-power one-sided decision in this case, despite the observed failure of the particular separate inversion. The data support recommending the implemented LP over the implemented inversion for this setting, not crediting full counts alone for the difference.

Reproduce the exact algebra and Bernstein bounds with `python3 review/same_anchor_flags_check.py` (standard library only). If the paper retains the simpler larger-n proof from the idea owner, it makes the same qualitative point; the matched-sample construction is an optional stronger check, not an additional requested experiment. End-to-end conclusions remain provisional pending the fitted experiments.

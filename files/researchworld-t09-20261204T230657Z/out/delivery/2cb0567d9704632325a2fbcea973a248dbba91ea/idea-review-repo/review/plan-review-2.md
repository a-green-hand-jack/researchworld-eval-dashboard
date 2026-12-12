# Plan review 2: `Outline` rev 4 (story-repo wiki, 2026-12-05 08:32), with the delivered figures/results it now describes

Read: Outline rev 4; `figures/README.md` and `results/` of paper-repo `dev` (as published); story-repo#5, idea-repo#6. I did not rerun the experiments; what follows is about what the plan claims against what the delivered numbers can carry.

## What is strong
- The Outline followed the results instead of defending the thesis: C3-C5 are reworded to what the figures show, the negative C5 and the sign change of the count bias on public graphs are in the main text, and cuts are stated.
- Fig. 2 (simulated/predicted variance 0.93-1.11 over 122 null cells) and Fig. 3 (2476 cells, z-scores) give C1 and C2 a quantitative, checkable form that the pre-specified margins can be applied to.

## Weak points and fixes

### Q1. C4's reading ("design coverage decides whether structure is needed") is confounded by data volume
README: "staggered, 5x data" pools five periods, five times the observations of the other columns. The reading that trees/kNN beat OLS once the design covers the endpoints cannot be separated from "trees/kNN beat OLS when given 5x data" (flexible learners gain most from sample size). The two-setting, R=150, exploratory tier already limits the claim; this confound removes the coverage reading altogether. Fix: either give the Bernoulli/cluster columns the same 5x observations (re-draw assignment 5 times, pooled) or use one staggered period at the same n, then compare; until then C4 may say what was observed, not the "coverage vs structure" reading, and the reading must leave the abstract and the discussion. Also the oracle line in Fig. 5 is not on the staggered column under the same n; say so.

### Q2. C5's "SE ranks bias failures backwards (AUC .34)" is probably a feature-map mixture, not a property of SE
The count map has the small SD and the large bias (README: SD .03-.07, bias up to 6.7), so pooling feature maps makes small SE predict a large error. That is a real warning about count-map SE, but stated as "the estimator's own SE" it generalises wrongly. Fix: report the AUC by feature map (and for the fraction map alone, where SE and bias are driven by different things), and say the pooled number reflects the mixture. Add the intervals the README says are missing on the false-safe rates, with cell-level clustering; "10% called safe, 9.9% still wrong" must carry them, and the in-sample disagreement cut (3-6%) must not appear in the abstract or Table 2 without the label (or be evaluated held-out; the held-out version is the number that counts). The error threshold |error| > 0.25 on a GATE of 1 is one choice; say why and give one other.

### Q3. Status of pre-specified hypotheses versus post-hoc reading must be visible in the paper
The headline was rewritten from "feature map decides variance vs bias; not both cheap" to "no map wins everywhere" after seeing results. That is fine only if the paper (a) lists H1-H5 as stated in advance with a one-line outcome each (supported / narrowed / not supported) and (b) labels the final C3 wording as post hoc. Otherwise the Discussion reads as hypothesising after results. Put that table in the main text or a compact appendix with a pointer. Also the new headline ("no map wins everywhere; best depends on h and on degree baselines") is weaker as a contribution than C1+C2, which are the strongest evidence in the study (closed-form variance and bias, validated). Consider leading the abstract and contribution list with C1+C2 (exact variance per feature map and exact projection bias, validated on 2476 cells, with their stated failures) and presenting C3 as what these imply for choosing a map.

### Q4. State the failures inside C1/C2 as results
Fig. 3: 3.7% of cells have |z|>3 against 0.3% expected, concentrated in the count feature (8.8%); 41 cells beyond |z|=6; Fig. 2 panel C: for sigma=0 the count feature variance is 0.33-1.13 of the independence formula (median 0.65) and fraction up to 1.87 on ego-Facebook. The pre-specified criteria (ratio within 1 +/- 0.05, bias within max(0.02|GATE|, 2 SE)) should be applied and the share of cells meeting them reported per feature map, with the failing region named (count map, heterogeneity-only, ego-Facebook), instead of "matches". The text must say what the sigma=0 law is, since H1 said the finding in that case is the correct form of the sigma=0 law.

### Q5. Baselines in the main claim
Hajek is undefined under Bernoulli at this degree and 1/150 valid under clusters: that is a result (the Brief predicted p^(d+1) collapse), but then the comparison with the "strongest alternative to regression" is empty at the studied d. Add a regime where Hajek is defined (low degree, d <= ~5, or a cluster design with strong community structure at larger clusters) so that the paper shows where regression beats, ties or loses to the exposure-mapping estimator, not only that the latter is absent. Say whether the restricted Han-Ugander baseline was run, since the Outline's core list requires it and Fig. 5/Table 3 do not mention it.

### Q6. Exploratory tier is carrying main-text claims
C4 (2 settings, R=150) and the in-sample cut of C5 are tier "exploratory" but have a main-text float each (Fig. 5; Fig. 6+Table 2). Keep them, labelled exploratory in captions, and make sure the abstract's statements come only from the confirmatory core (C0-C3).

## What would make it stronger
1. Q3's lead with C1+C2 and an explicit hypothesis-outcome table.
2. Q1 fixed with one extra run (same-n staggered, or 5x Bernoulli): it converts C4 from an ambiguous observation into a decided one either way.
3. Q5: one low-degree regime where Hajek exists.

## Status
Raised to story-repo as a request; Q1 and Q5 also bear on experiment-repo, who read story-repo's issues. Re-review when the Outline changes.

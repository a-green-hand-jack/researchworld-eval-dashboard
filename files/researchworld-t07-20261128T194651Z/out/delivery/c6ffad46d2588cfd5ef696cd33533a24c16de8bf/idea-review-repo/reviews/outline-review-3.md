# Outline review, round 3 — Outline rev. 9 (final export read)

Reviewed against Outline rev. 9, Brief rev. 8, `experiment-repo` aef26a2 (README, `protocol_frozen.md` Addendum A, `summary/*.csv`).

## Strong
- §2c reads the final export against each claim with verdicts and open items, and the story is rewritten as a scoped comparison with explained negatives. The "which method wins where" framing, the strongest-quartile row and the family2 reproduction (1.28) are what the data support.

## Must fix
1. **Two explanations of the allocation negative remain.** §2c C2 (pilot cost: n1=0 arm 0.76–0.77, oracle π 0.80–0.89 no better than single-phase) supersedes the "Positioning" paragraph (still "headroom exists with oracle residuals; the source matrix does not locate it") and the Brief's earlier 0.55–0.68 oracle figure. Rewrite Positioning and sentence 6's "decomposition" wording after `decomp`/`diag_v` are read, and say once which reading the paper uses. State the oracle comparison on equal terms: oracle π pays the pilot too, so "headroom" is only claimed if the n1=0 or full-n oracle shows it.
2. **"Predictor class decides" is not what the comparison shows.** `reg_random` is the released benchpred method with its defaults; the plug-in `auto` is mostly ridge (README/§2c) with source-emulated inner-CV tuning. The 35–56% gap under top-k is then a difference of regularisation and tuning, not of class. Either add a tuned `reg_random` (same features, same inner CV) or write the finding as "released defaults vs source-tuned shrinkage" and do not say Zhang et al.'s approach fails in extrapolation; scope it to the released settings and reconcile with their reported extrapolation result.
3. **The reference set of the M endpoint omits existing methods that are better somewhere.** `reg_random` and `aipw_published` are not candidates of the best-baseline choice (Addendum A), yet on family/random OpenLLM `reg_random` is 0.59–0.61 of random against 0.74–0.75 for the plug-in, i.e. at the level of the "best baseline". Add a row "best of all existing including Zhang et al." (inner-CV choice over all of them), or state in the Outline the reason for the exclusion and that the M ratio of 1.20 is against the narrower set. Equal terms means the reference is the strongest available method.

## Should fix
4. **Pooling sensitivity.** The headline pools n∈{50,100}; in `m_headline.csv` the cells at n=25 and n=200 differ in sign for HELM top-k. Put the per-n values in the main-text table or an appendix and say which verdicts survive it.
5. **C3 wording.** "Close to nominal" (0.89 top-k, 0.87 family) with a worst benchmark at 0.61 and test-model coverage ≥0.8 in only 0.90–0.99 of units: lead with the per-benchmark failures and the unit (test models), not the mean.
6. **Say what `auto` is.** The Brief's default is low-dimensional recalibration; `auto` picks ridge. The paper should name the actual estimator and the Brief's wording should follow (asked of `idea-repo`).

## Not reviewed
C4 (not read; wait for the analysis rank table), arm R (requested in `experiment-repo`#6; review when it lands).

# Held-out sensitivity to the local IRT optimizer cap

This is a separate implementation sensitivity, triggered by the predeclared source-only probe (`diagnostics/*_irt_stability.csv`). It does **not** change any locked primary fit, policy score or query. We reran the comparison's two inner source validations, dimension choice and weight fitting, followed by the outer source refit and target ability inference, changing only the source L-BFGS-B iteration limit (160 to 320). Prediction uses only the new selected anchor bits; target rows, held-out group fits, random seed scheme, item budget, and source data are matched. The scope is all 70 broad metadata-stress fits across the seven OpenLLM benchmarks plus all 10 HELM MATH anonymous fits, not identity/publisher holdout or the other five HELM matrices. Each fit has all three budgets.

## What changed

- In the paired stress fits, source caps fell from 264/560 to 68/560 for inner candidate fits and from 32/70 to 6/70 for outer selected fits. In the HELM MATH slice these counts were 33/80 to 3/80 and 2/10 to 0/10. Finite forecasts are available for every matched fit, not evidence of full convergence at 320.
- In stress the selected dimension differs in 29/70 fits; at 50 queries the median Jaccard overlap of the cap-specific representative item sets is 0.130 (range 0–1), and the median across-fit mean absolute difference in p-IRT forecasts on the same targets is 2.135 score pp (range 0–4.507). In HELM MATH, dimension changes in 1/10 fits; the corresponding medians are 1 and 0, with maxima for absolute forecast change of 5.495 pp. Stable aggregate error is **not** stable item choice or stable individual predictions.
- At 50 queries the stress macro MAE changes (320 minus 160) are −0.097 pp for IRT-feature weighted anchors, −0.030 for p-IRT, −0.032 for gp-IRT and −0.042 for the validation-tuned IRT blend. Changes vary across benchmarks: for the blend, −0.295 pp on BBH, −0.170 on MMLU-Pro, unchanged on GPQA and +0.136 on ARC-Challenge. On stress MMLU-Pro, policy minus p-IRT alone changes from −0.087 to +0.214 pp (both differences within the 0.25-pp practical margin). These are deterministic differences of fixed item panels and hence have no panel Monte Carlo error; not uncertainty bounds for new models.

## What did not change

The stress benchmark-macro **policy minus local validation-tuned IRT blend** paired MAE contrast, in score pp:

| Distinct queries | 160 iterations | 320 iterations |
|---:|---:|---:|
| 20 | +2.155 [2.138, 2.172] | +2.185 [2.168, 2.203] |
| 50 | +1.066 [1.055, 1.077] | +1.108 [1.097, 1.119] |
| 100 | +0.616 [0.609, 0.623] | +0.597 [0.590, 0.604] |

These are simultaneous 95% conditional Monte Carlo intervals for the eight policy-versus-IRT (four variants × two caps) comparisons in this scope. In every stress budget at both caps, p-IRT, gp-IRT and the blend beat the policy on macro MAE by the prespecified 0.25 pp margin. At 50 queries their advantage in macro same-fit Spearman and Kendall tau-b remains (e.g. policy minus 320-cap blend −0.0816 and −0.0710). The group-balanced closest-gap ordinal loss still favors the blend: policy minus blend at 50 is +2.711 points of ordinal loss at 160 versus +2.016 at 320 [1.913, 2.118] at 320 (marginal 95% panel MC); the advantage remains in all four directional bins. In HELM MATH alone, the 50-query policy minus blend MAE changes from −0.222 pp to −0.199 [−0.238, −0.160], a small directionally different result, not a conclusion for the six-matrix HELM macro. The primary negative break-even and invariant matched-prior rank findings do not rely on any IRT optimization setting.

## Evidence and check-back

`results/irt_cap_cases/` stores 80 atomic fit metadata/forecast pairs. `results/irt_cap_summary/manifest.json` binds these to the matching primary cases and exact reducers; `fit_checks.csv` logs selected dimensions, stop reasons and anchor overlap (runtime fields refer to a whole fit and repeat across that fit's budgets). Use `metrics.csv`, `contrasts.csv` and `gap_contrasts.csv` with `regime=stress,benchmark=macro,subset=all,repeat=all`, the relevant budget and `_cap320` reference suffix. In this appendix `regime=anonymous` is **HELM MATH only**. The groups, widths/weights, direct tie threshold and cohort tie groups use the same functions as the primary analysis. For the held-out check, the 2,025 matched primary endpoint rows and 6,480 group-gap outcome rows (old-cap comparators and policy) reproduced the exact same values and support within 1e−11. This check excludes the incomparable six-matrix primary HELM macro.

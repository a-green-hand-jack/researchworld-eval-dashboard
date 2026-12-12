# Review of paper-repo#15 — main at dcbf514fa346 (candidate v4), into `release`

Read: `document` branch `main/document.pdf` (built-from dcbf514fa346…, 18 pp, main text ends p. 9, AI-use statement p. 10), checked against experiment-repo `results/` at 59633847f469 (`SUMMARY.md`, `ablation.csv`, `coverage_width.csv`, `construction.csv`, `quantile_ceiling.csv`, `diagnostic_quantile.csv`, `coverage_secondary.csv`).

## Status of the v3 findings
M1 abstract/intro: addressed (abstract now ~190 words, in words, one hedge; intro defines D and states the result before the contribution list). M2: addressed — Fig. 2 puts mean coverage/width on the real pools, all cells, in the main text. M3 (misattributed construction shares): addressed except for the bootstrap sentence below. M4 ("five" rows), M5 (0.993–1.057, matching experiment-repo SUMMARY E6 (1)), M6 (ceiling defined as the room of the calibrated class; exceedances reported: 11 of 12 and 1 of 12): addressed and re-checked against `quantile_ceiling.csv`. m1–m4 addressed (references now include the data sources; Table 5 has `lin-in`).

## Re-checked this round and matching the code
§5.4 counts (24/102 PPI++ covers, 44 isotonic; 24/18/2; ratios 1.001–1.102; never below 1.000; f+X 1.003–1.087 and 1.024–1.227 over 27); §5.5 (60 comparisons; 24 ratios at n=1000 0.993–1.057, 18 f-only 0.993–1.033; 45/112, 40/104); §5.3 against the E2 table (0.07 / 0.4 thresholds, 0.924, 0.830, 0.687; ceilings 0.745/0.639; 10 of 22, median 300); §5.6 quantile matched ranges, 11 of 12, 6 separated, census 0.001; Appendix A quantile diagnostic (0.008; 0.002–0.050; +0.001/+0.014); §5.7 shares 39/61/81/19/87/6/58/74/48; E5 96/69/0, 91/92.

## Findings (must)
- N1 (error, §5.7). "The Student-t interval also helps (74% … 87% …) and the studentised bootstrap does not (58% and 48%)." In `construction.csv` the bootstrap-t covers in 58.1% of cells for PPI++ against 38.7% for its Wald interval, so it does help PPI++ (+19 points, the same size as the estimator effect the paper contrasts it with); it hurts only the isotonic estimator (48.4% against Wald 58.1%). Answer: say it helps PPI++ (39→58%) and does not help the isotonic estimator (58→48%).
- N2 (contradiction, §6). "A U-shape never gains." §5.3 and §5.5 report that on U-shaped populations the binned, spline and boosted-tree calibrators are narrower in all four cells (0.810–0.936; binned 0.90, 0.82, 0.52) with valid coverage. Only the monotone (isotonic) calibrator never gains. Answer: "A monotone calibrator never gains on a U-shape; binned or spline calibrators do (§5.5)".
- N3 (abstract vs Table 1). "the ceiling for a mean is below 1% of the interval width": Table 1(a) gives 1.24% for gene expression as N/n→∞ (0.52% at N/n=10). "For regression coefficients the ceiling is 5–21%" mixes N/n=1 (5.0–11.1) and N/n=10 (9.6–21.3), while the next sentence fixes N/n=10 for quantiles. Answer: state N/n = 10 for the mean and OLS figures (below 0.6%; 10–21%) or give both ranges.

## Findings (may)
- n1 §5.5: "none of the 60 comparisons … is narrower" counts 12 finite-population demonstrations and 15 non-covering cells that the protocol does not rank; Table 5(a) has 33 ranked comparisons (8 cells). Give the 33.
- n2 §5.4: "the estimated standard error is 10–20% too small" at n=30; `se_over_sd` is 0.95 (AlphaFold, N=30) to 0.82 (census income, N=300), i.e. 5–18%. Restate.
- n3 §5.6 states the grid n ∈ {100,300,1000} but then reports an n=3000 census-income extension; say it is an added run (as SUMMARY E8 does).
- n4 Fig. 2 and Fig. 3 are small at print size: the n=30–100 markers in Fig. 2(a) overlap and the quantile coverage panels of Fig. 3 are hard to read; Appendix Table 4 carries the numbers, so this is not blocking.

## Conclusion
The research and its reporting now match the code except N1–N3, which are wording fixes in the abstract, §5.7 and §6. Not approved at dcbf514fa346; changes requested.

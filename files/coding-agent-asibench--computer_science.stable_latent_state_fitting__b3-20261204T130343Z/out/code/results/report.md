# 11 recurring regimes across 6 streams

The data contain **11,935 symbols** from a 32-symbol alphabet. A categorical first-order hidden Markov model accounts for repeated symbol profiles and their persistence. The streams share one transition matrix and one emission matrix, but each starts anew from the fitted initial distribution. Maximum likelihood integrates over the state sequences; it does not fit to hard labels.

## Resolution choice

**Use 11 rows.** Minimum BIC instead prefers 6; the best held-out one-step score on this particular split prefers 9. Those are useful comparisons, but neither criterion rewards a regime simply for being persistent, recurrent, and distinguishable by where it occurs in the stream.

At the high-count end, the median marginal gain across the last three increments is 0.788 nats per new parameter. The descriptive screen requires a gain above 0.946 (1.20× that plateau) and a supported split, not a raw maximum of training fit. Both children must carry at least 2.5% overall posterior mass, win at least 1% of positions in each stream, and have mean dwell of at least two positions. Distinctness is an emission Jensen–Shannon divergence of at least 0.10 nats, or at least a 1.6× dwell ratio together with 0.25 total variation between exit destinations pooled onto the coarser rows. The more uncertain child must have posterior-weighted entropy at most 0.95 nats; median aligned overlap for the less reproducible child must be at least 0.55 among the other runs within 3 log-likelihood nats. These are practical resolution screens, not hypothesis tests.

Using plateau multipliers of 1.10, 1.20 and 1.30 gives row counts 11, 11, 11.

| Rows | Free values | Log L | Δ log L | Δ log L / Δ free values | BIC | Min soft mass | Min hard fraction | Mean entropy | Mean max weight |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 31 | -37684.79 | — | — | 75660.59 | 100.0% | 100.0% | 0.000 | 1.000 |
| 2 | 65 | -36561.39 | 1123.40 | 33.041 | 73732.96 | 47.5% | 47.5% | 0.199 | 0.919 |
| 3 | 101 | -35796.57 | 764.82 | 21.245 | 72541.25 | 29.5% | 29.3% | 0.255 | 0.903 |
| 4 | 139 | -35245.88 | 550.69 | 14.492 | 71796.58 | 16.1% | 16.0% | 0.276 | 0.900 |
| 5 | 179 | -34853.00 | 392.87 | 9.822 | 71386.32 | 13.0% | 12.3% | 0.318 | 0.888 |
| 6 | 221 | -34629.16 | 223.84 | 5.330 | 71332.90 | 8.0% | 7.6% | 0.348 | 0.879 |
| 7 | 265 | -34426.07 | 203.09 | 4.616 | 71339.76 | 8.0% | 7.7% | 0.360 | 0.877 |
| 8 | 311 | -34284.34 | 141.73 | 3.081 | 71488.11 | 4.3% | 3.9% | 0.373 | 0.874 |
| 9 | 359 | -34184.56 | 99.78 | 2.079 | 71739.14 | 4.3% | 4.0% | 0.396 | 0.868 |
| 10 | 409 | -34110.62 | 73.94 | 1.479 | 72060.62 | 4.3% | 4.0% | 0.407 | 0.865 |
| 11 | 461 | -34056.85 | 53.77 | 1.034 | 72441.21 | 3.9% | 3.7% | 0.476 | 0.837 |
| 12 | 515 | -34014.30 | 42.55 | 0.788 | 72863.02 | 2.7% | 2.5% | 0.471 | 0.840 |
| 13 | 571 | -33969.13 | 45.17 | 0.807 | 73298.37 | 2.7% | 2.5% | 0.466 | 0.842 |
| 14 | 629 | -33924.89 | 44.24 | 0.763 | 73754.36 | 2.8% | 2.7% | 0.497 | 0.831 |

To compare adjacent fits, each finer row is assigned to the coarser row with the greatest soft trajectory overlap. This diagnoses splits; adjacent models were fitted separately and are not required to be exactly nested. IDs in this table are local to each candidate, ordered by descending soft occupancy.

| Rows | Coarse parent → finer pair | Smaller mass | Weakest within-stream hard fraction | Emission JS (nats) | Dwell ratio | Exit TV | Less stable child overlap |
|---:|:---|---:|---:|---:|---:|---:|---:|
| 7 | 1 → 4, 5 | 8.1% | 5.9% | 0.178 | 1.77 | 0.423 | 1.000 |
| 8 | 2 → 4, 7 | 4.3% | 2.1% | 0.284 | 1.53 | 0.435 | 0.997 |
| 9 | 2 → 6, 7 | 6.3% | 3.2% | 0.217 | 1.16 | 0.495 | 0.994 |
| 10 | 3 → 6, 8 | 4.7% | 3.6% | 0.199 | 1.02 | 0.467 | 1.000 |
| 11 | 0 → 0, 5 | 7.0% | 3.5% | 0.098 | 3.17 | 0.676 | 0.970 |
| 12 | 8 → 10, 11 | 2.7% | 1.2% | 0.192 | 1.30 | 0.630 | 0.968 |
| 13 | 6 → 8, 10 | 3.4% | 1.8% | 0.151 | 1.33 | 0.455 | 0.950 |
| 14 | 0 → 1, 2 | 11.6% | 7.4% | 0.053 | 1.16 | 0.629 | 0.951 |

A row overlap of 1 means identical posterior trajectories after alignment; the denominator is the sum of the two aligned rows’ masses. The split statistic is the median across near-optimal runs of the lower child overlap.

- **Why not just use fewer rows?** From 9 to 10 rows, an additional split gains 73.9 nats. Its two rows favor different symbols (sym_01, sym_11, sym_07 versus sym_02, sym_12, sym_31), carry at least 4.7% of the posterior each, and differ by 0.199 nats in emission JS.
- **What the final split preserves.** The 10-row fit pools rows 0 and 5, which both favor sym_04 and have overlapping symbol profiles (JS 0.098). Row 0 lasts 12.7 positions on average and, conditional on a change, goes to row 5 76.9% of the time. Row 5 lasts 4.0 positions and most often exits to row 8 (36.5% of exits). The expected counts are 165.2 for 0→5 and 76.4 for 5→8. Row 5 accounts for 7.0% of all posterior mass and at least 5.1% in each stream. Its assignments are less certain than row 0’s (row-weighted entropies 0.735 vs. 0.435 nats). Keeping both rows preserves that recurring difference in local order without pretending all boundaries are known.
- **Why stop here?** Finer fits improve the training objective (12: +42.5, 13: +45.2, 14: +44.2 nats), but their gain per parameter is in the plateau range. Finer rows are not universally empty or uncertain; some produce plausible finer profiles, but a high-likelihood alternative may split the data differently. For 12 rows the proposed split supports a smaller child (2.7% soft mass), and the worse child’s restart overlap ranges from 0.045 to 0.997 among 6 other fits within three nats.

## Selected-regime profiles

The occupancy-weighted entropy uses the full posterior at every position, weighting a position by its probability of belonging to the row. Dwell is the mean of the fitted geometric run-length law; it is not estimated from hard label runs.

| Row | Soft mass | Hard fraction | Min stream mass | Dwell | Row-weighted entropy | Top emissions (probability) | Most likely exit |
|---:|---:|---:|---:|---:|---:|:---|:---|
| 0 | 22.8% | 24.5% | 15.2% | 12.7 | 0.435 | sym_04 (26.1%), sym_13 (19.4%), sym_09 (10.9%), sym_30 (7.8%) | 5 (76.9%) |
| 1 | 15.5% | 16.0% | 11.7% | 15.2 | 0.309 | sym_15 (27.4%), sym_09 (25.8%), sym_31 (7.9%), sym_18 (7.7%) | 2 (29.5%) |
| 2 | 11.7% | 11.8% | 7.5% | 12.5 | 0.331 | sym_10 (17.9%), sym_16 (12.5%), sym_08 (9.2%), sym_31 (7.8%) | 10 (31.9%) |
| 3 | 8.1% | 8.0% | 6.2% | 6.8 | 0.490 | sym_08 (28.2%), sym_15 (18.8%), sym_13 (10.8%), sym_31 (7.9%) | 1 (39.5%) |
| 4 | 7.5% | 7.4% | 5.4% | 8.5 | 0.374 | sym_03 (27.0%), sym_12 (25.1%), sym_11 (10.3%), sym_31 (9.4%) | 0 (45.6%) |
| 5 | 7.0% | 5.8% | 5.1% | 4.0 | 0.735 | sym_04 (18.7%), sym_13 (18.6%), sym_31 (12.5%), sym_09 (11.0%) | 8 (36.5%) |
| 6 | 6.9% | 6.8% | 4.1% | 4.8 | 0.609 | sym_07 (24.7%), sym_14 (18.6%), sym_15 (10.3%), sym_18 (7.5%) | 3 (36.9%) |
| 7 | 6.5% | 6.4% | 4.4% | 5.0 | 0.641 | sym_01 (26.5%), sym_11 (17.9%), sym_07 (11.2%), sym_12 (8.1%) | 9 (39.0%) |
| 8 | 5.4% | 5.0% | 3.9% | 4.1 | 0.622 | sym_06 (30.0%), sym_14 (18.4%), sym_13 (9.5%), sym_31 (8.5%) | 6 (48.8%) |
| 9 | 4.7% | 4.5% | 3.8% | 4.9 | 0.668 | sym_02 (22.4%), sym_12 (16.6%), sym_31 (9.7%), sym_11 (7.6%) | 4 (20.7%) |
| 10 | 3.9% | 3.7% | 2.1% | 4.0 | 0.558 | sym_00 (26.9%), sym_11 (20.3%), sym_05 (14.0%), sym_31 (7.7%) | 7 (42.8%) |

Posterior mean of the largest position weight is 0.837; 55.7% of positions have a largest weight ≥0.90 and 15.3% are below 0.60. Posterior expected changes are 1618.2 out of 11,929 within-stream edges (13.6%). Positionwise maximum-posterior labels and the separately decoded Viterbi path agree at 92.4% of positions. The submitted labels are positionwise maxima: they minimize posterior expected position error, not whole-path error.

## Observable ordering and held-out checks

Observed symbol-pair frequencies are compared with model-implied pair probabilities using the fitted initial distribution and actual stream lengths. The independent baseline uses the empirical source and destination marginals. Entries are JS divergences in nats (smaller is closer); empirical finite-sample noise is included.

| Rows | Lag 1 | Lag 2 | Lag 4 | Lag 8 | Lag 16 |
|:---|---:|---:|---:|---:|---:|
| Independent | 0.04305 | 0.03499 | 0.02711 | 0.01834 | 0.01281 |
| 1 | 0.04305 | 0.03499 | 0.02711 | 0.01834 | 0.01283 |
| 2 | 0.03204 | 0.02600 | 0.02185 | 0.01616 | 0.01245 |
| 3 | 0.02511 | 0.02054 | 0.01786 | 0.01428 | 0.01164 |
| 4 | 0.02026 | 0.01691 | 0.01558 | 0.01297 | 0.01117 |
| 5 | 0.01569 | 0.01400 | 0.01391 | 0.01240 | 0.01116 |
| 6 | 0.01384 | 0.01242 | 0.01303 | 0.01189 | 0.01112 |
| 7 | 0.01296 | 0.01165 | 0.01263 | 0.01135 | 0.01107 |
| 8 | 0.01164 | 0.01067 | 0.01226 | 0.01124 | 0.01106 |
| 9 | 0.01071 | 0.01020 | 0.01212 | 0.01112 | 0.01103 |
| 10 | 0.01038 | 0.00992 | 0.01198 | 0.01116 | 0.01100 |
| 11 | 0.01020 | 0.00993 | 0.01194 | 0.01113 | 0.01099 |
| 12 | 0.01029 | 0.00985 | 0.01196 | 0.01112 | 0.01096 |
| 13 | 0.01023 | 0.00983 | 0.01195 | 0.01115 | 0.01098 |
| 14 | 0.01024 | 0.00975 | 0.01193 | 0.01113 | 0.01100 |

For forecasting, separately refit row counts 1–13 on the first 5 streams from fresh starts, then score only seq_05. Horizon h conditions on its prefix through t−h and does not see the intervening symbols. The same 1,895 target positions are used at all horizons. Scores are mean log probabilities (larger is better). This is one held-out stream, not a cross-validated ranking or a significance test.

| Rows | Horizon 1 | Horizon 4 | Horizon 12 |
|---:|---:|---:|---:|
| 1 | -3.19953 | -3.19953 | -3.19953 |
| 2 | -3.12063 | -3.16721 | -3.19503 |
| 3 | -3.05090 | -3.12415 | -3.18625 |
| 4 | -3.01089 | -3.10695 | -3.17432 |
| 5 | -2.98591 | -3.09856 | -3.17669 |
| 6 | -2.96593 | -3.08965 | -3.17768 |
| 7 | -2.94997 | -3.07871 | -3.17572 |
| 8 | -2.93301 | -3.07267 | -3.17352 |
| 9 | -2.93292 | -3.07150 | -3.17319 |
| 10 | -2.93410 | -3.07133 | -3.17326 |
| 11 | -2.93600 | -3.07616 | -3.17240 |
| 12 | -2.93951 | -3.07736 | -3.17319 |
| 13 | -2.94225 | -3.07841 | -3.17210 |

The restricted 11-row model, aligned on training streams only, gives **92.2%** hard-label agreement with the submitted model on seq_05. This comparison measures sensitivity to refitting, not label accuracy.
On that stream the split’s two trajectories have aligned overlaps of 0.947 and 0.840. In the restricted fit the corresponding dwell means are 13.8 and 5.5; their posterior masses on the excluded stream are 17.8% and 6.7%.

## Reproducibility and numerical checks

The selected fit is run 16 of 31 separate starts. Its final log likelihood is -34056.847667967; the final relative gain is 1.54e-10. Starts include independent random parameters, perturbed splits of the previous candidate, and independent perturbations of an incumbent near the elbow. The latter check the basin locally and are not independent replications of the data.
Among the 7 other starts within three nats, matched marginal weight overlap (1 minus mean per-position TV) ranges from 0.9257 to 0.9999, and hard agreement ranges from 93.2% to 100.0%. The lower end reflects likelihood-near alternatives, not random-seed irreproducibility.

| Numerical check | Absolute error |
|:---|---:|
| Max transition row sum error | 2.220e-16 |
| Max emission row sum error | 2.220e-16 |
| Initial distribution sum error | 0.000e+00 |
| Max local posterior row sum error | 3.331e-16 |
| Neighbor joint fraction sum error | 0.000e+00 |
| Max neighbor conditional row sum error | 2.220e-16 |
| Total neighbor weight error vs. within-stream edge count | 0.000e+00 |
| Max neighbor source marginal error vs. nonterminal posterior mass | 1.319e-11 |
| Max neighbor destination marginal error vs. noninitial posterior mass | 1.319e-11 |
| Max individual pair-to-position marginal error (independent decoder) | 6.661e-16 |
| Max posterior difference vs. independent decoder | 1.277e-14 |
| Max predictive log increment difference vs. independent decoder | 8.882e-16 |
| Max summed pair weight difference vs. independent decoder | 9.095e-12 |
| Objective error vs. final trace entry | 0.000e+00 |
| Objective error vs. sum of stream contributions | 0.000e+00 |
| Max transition difference vs. one EM update | 1.461e-07 |
| Max emission difference vs. one EM update | 1.089e-07 |
| Max initial probability difference vs. one EM update | 2.965e-08 |
| Largest downward objective step over reported runs | 0.000e+00 |
| Seeded replay max parameter difference | 0.000e+00 |
| Seeded replay max posterior difference | 6.106e-16 |
| Seeded replay max trace difference | 0.000e+00 |

All distribution tables are finite and nonnegative. Row labels are integers ordered by posterior mass in the selected fit. `matrix_a.csv` is the from-row → to-row transition matrix, `matrix_b.csv` is the emission matrix, and `vector_a.csv` is the initial state distribution. The initial vector is estimated from only six starts, so it is not a measure of long-run prevalence.

`local_weights.npy` contains full-stream smoothed posteriors in ascending `global_index` order. `neighbor_summary.csv` sums joint two-position posteriors only over adjacent positions of the same stream. `weight` is the expected raw edge count; `joint_fraction` divides by all edges; `conditional_value` divides by the expected source mass. `stream_diagnostics.csv` uses log predictive increments whose sum gives the stream log likelihood; its dominant fraction uses hard labels. `candidate_summary.csv` reports log likelihood, number of free simplex values, and BIC = −2 log L + p log(N). `fit_trace.csv` reports accepted outer iterations, with zero relative change for step zero.

The scaled forward and backward passes are hand-implemented in NumPy. Block products give exact boundary messages, not independently reset chunks. EM updates each simplex from expected counts; a square-root-coordinate extrapolation is accepted only if it beats the corresponding plain EM updates. A separate unblocked forward/backward calculation checks likelihoods, position weights and aggregate neighbor weights. All initialization seeds are deterministic.

The model assumes stationary parameters within streams, conditionally independent emissions, and geometric dwell by row. This is a reproducible resolution of the recurring patterns, not proof of a unique data-generating mechanism.

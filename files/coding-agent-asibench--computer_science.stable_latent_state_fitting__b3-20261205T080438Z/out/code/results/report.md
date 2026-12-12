# Recurring regimes in the categorical streams

**Selected: 12 latent rows.** A first-order categorical hidden Markov model uses one transition matrix and one emission matrix shared across the 6 streams. It starts afresh at each stream boundary.

## Selection and sensitivity

The row count was chosen on the 5 development streams, leaving **seq_05** untouched for the independent check below. All candidates were then fitted for comparison on all six streams. Full-data BIC alone would choose **6** rows. BIC is a compactness reference, not a test for the presence of a recurring regime, and the likelihood is a descriptive fit measure, not a penalty or an out-of-sample score.

- **What coarser fits lose.** From 11 to 12 rows, development log likelihood rises by 46.5 nats (0.86 per added free value). Development rows 4 and 10 are chiefly absorbed by row 4 of the coarser fit (soft overlaps 85.8% and 83.2%). They favor symbols 4 and 13, with emission JS distance 0.247, next-symbol TV 0.199, and mean within-pair posterior certainty 0.886. They account for 11.6% and 12.0% of all argmax labels on development data. The split keeps two recurring symbol profiles, not just a few unusual points.
- **Why stop here.** Later gains flatten (13 rows: 37.2 nats (0.66/free value), 14 rows: 41.3 nats (0.71/free value)). The smallest hard shares are 13 rows: 1.8%, 14 rows: 2.0%; at 12 rows the least-used row has 3.3% hard usage overall and every row reaches at least 2.3% in every development stream. Mean posterior entropy at 11, 12, and 13 rows is 0.443, 0.483, and 0.470, respectively. Lower entropy alone would reward merging, and a smaller extra row can be confident without resolving a widely recurring ambiguity. Near-best finer solutions can exchange which profile is subdivided: at 13 rows the next-best run is 3.51 nats behind with 88.3% aligned label agreement. An alternative 12-row fit within one nat agrees at 100.0%; there is still uncertainty across different local optima.
- **Operating rule.** On the development profile, retain the highest count with a materially occupied and resolved split: gain at least 0.80 nats per added free value, each row at least 3% soft and hard usage pooled and 1% hard in each stream, and evidence for splitting a coarse row (each overlap ≥0.55, pair certainty ≥0.80, and emission JS ≥0.20 or pooled routing TV ≥0.15). These are descriptive cutoffs after inspecting the development profile, not hypothesis tests. Varying the gain floor from 0.75 to 0.85 and pooled usage from 2.5% to 3.25% gave counts 12 on the tested grid.

The table gives the best fits found (not certified global maxima). H is mean posterior entropy in nats; hard usage is the fraction with that row as pointwise argmax. Gains are relative to the preceding row count; gains/free value use the change in the nominal simplex parameter count.

| Rows | Dev. log L | Dev. gain | Full log L | Full gain | Full gain/free | Full BIC | Min. soft / hard | Mean H | Mean max. weight |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | -31585.73 | – | -37684.79 | – | – | 75660.59 | 100.0% / 100.0% | 0.000 | 1.000 |
| 2 | -30616.34 | 969.39 | -36561.39 | 1123.40 | 33.04 | 73732.96 | 47.5% / 47.5% | 0.199 | 0.919 |
| 3 | -29987.70 | 628.64 | -35796.57 | 764.82 | 21.25 | 72541.25 | 29.5% / 29.3% | 0.255 | 0.903 |
| 4 | -29517.81 | 469.89 | -35245.88 | 550.69 | 14.49 | 71796.58 | 16.1% / 16.0% | 0.276 | 0.900 |
| 5 | -29176.99 | 340.82 | -34853.00 | 392.87 | 9.82 | 71386.32 | 13.0% / 12.3% | 0.318 | 0.888 |
| 6 | -28995.40 | 181.59 | -34629.16 | 223.84 | 5.33 | 71332.90 | 8.0% / 7.6% | 0.348 | 0.879 |
| 7 | -28826.39 | 169.01 | -34426.07 | 203.09 | 4.62 | 71339.76 | 8.0% / 7.7% | 0.360 | 0.877 |
| 8 | -28727.95 | 98.44 | -34284.34 | 141.73 | 3.08 | 71488.11 | 4.3% / 3.9% | 0.373 | 0.874 |
| 9 | -28640.06 | 87.89 | -34184.56 | 99.78 | 2.08 | 71739.14 | 4.3% / 4.0% | 0.395 | 0.868 |
| 10 | -28572.78 | 67.28 | -34109.97 | 74.59 | 1.49 | 72059.31 | 4.2% / 3.9% | 0.406 | 0.865 |
| 11 | -28522.06 | 50.73 | -34056.61 | 53.36 | 1.03 | 72440.72 | 3.8% / 3.4% | 0.429 | 0.857 |
| 12 ✓ | -28475.56 | 46.50 | -34015.10 | 41.50 | 0.77 | 72864.63 | 4.1% / 3.9% | 0.505 | 0.825 |
| 13 | -28438.32 | 37.24 | -33973.19 | 41.92 | 0.75 | 73306.48 | 2.3% / 2.1% | 0.495 | 0.830 |
| 14 | -28397.07 | 41.25 | -33930.47 | 42.71 | 0.74 | 73765.51 | 2.4% / 2.3% | 0.547 | 0.807 |

### What changes near the selected granularity

Fine rows are paired when they both map to the same coarse row by normalized soft overlap. Emission contrast is square-root Jensen–Shannon divergence (natural logs); next-symbol TV compares the predicted next observed symbol `A @ B`. For routing TV, all fine rows that map to the same coarse row are pooled before comparing backward and forward latent routing. Pair certainty is the mean larger probability after normalizing to the two fine rows, weighted by their summed posterior mass.

| Coarse → fine | Fine rows | Hard usage | Parent overlap | Emission JS distance | Next-symbol TV | Forward / backward routing TV | Pair certainty |
|---|---|---|---|---:|---:|---:|---:|
| 11 → 12 (parent 4) | 4, 5 | 12.5%, 6.7% | 90.2%, 57.7% | 0.289 | 0.232 | 0.179 / 0.037 | 0.929 |
| 11 → 12 (parent 4) | 4, 10 | 12.5%, 10.3% | 90.2%, 89.4% | 0.238 | 0.189 | 0.021 / 0.039 | 0.885 |
| 11 → 12 (parent 4) | 5, 10 | 6.7%, 10.3% | 57.7%, 89.4% | 0.297 | 0.245 | 0.180 / 0.037 | 0.888 |
| 12 → 13 (parent 8) | 8, 11 | 7.6%, 2.1% | 79.3%, 22.1% | 0.464 | 0.403 | 0.088 / 0.218 | 0.955 |
| 12 → 14 (parent 8) | 8, 12 | 7.6%, 2.3% | 79.7%, 23.3% | 0.469 | 0.405 | 0.079 / 0.209 | 0.957 |
| 12 → 14 (parent 11) | 9, 13 | 7.2%, 8.3% | 85.0%, 89.1% | 0.355 | 0.233 | 0.103 / 0.080 | 0.817 |

## The submitted regimes

Mean largest posterior weight: **0.825**; largest weight below 0.70 at **26.3%** of positions. Low confidence reflects overlapping emissions and uncertainty around switches; the weights retain ambiguity that hard labels discard.

| Row | Top three emitted symbols (probability) | Soft mass | Hard use | Hard use by stream (min–max) | P(stay) | Mean dwell¹ | Strongest exit² |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | sym_00 (0.26), sym_11 (0.20), sym_05 (0.14) | 4.1% | 3.9% | 2.3%–6.4% | 0.748 | 4.0 | 1 (0.104) |
| 1 | sym_01 (0.27), sym_11 (0.18), sym_07 (0.12) | 6.3% | 6.4% | 4.1%–7.7% | 0.798 | 5.0 | 2 (0.077) |
| 2 | sym_02 (0.22), sym_12 (0.16), sym_31 (0.10) | 4.8% | 4.7% | 3.6%–6.1% | 0.799 | 5.0 | 3 (0.043) |
| 3 | sym_03 (0.27), sym_12 (0.25), sym_11 (0.10) | 7.6% | 7.6% | 5.5%–9.6% | 0.879 | 8.3 | 4 (0.026) |
| 4 | sym_04 (0.27), sym_13 (0.14), sym_09 (0.12) | 12.7% | 12.5% | 6.0%–18.9% | 0.932 | 14.7 | 10 (0.030) |
| 5 | sym_04 (0.22), sym_13 (0.18), sym_09 (0.13) | 6.6% | 6.7% | 5.6%–8.6% | 0.817 | 5.5 | 6 (0.089) |
| 6 | sym_06 (0.28), sym_14 (0.17), sym_13 (0.10) | 5.6% | 5.3% | 3.6%–6.9% | 0.771 | 4.4 | 7 (0.107) |
| 7 | sym_07 (0.24), sym_14 (0.19), sym_15 (0.10) | 7.0% | 6.9% | 3.6%–9.1% | 0.801 | 5.0 | 8 (0.077) |
| 8 | sym_08 (0.28), sym_15 (0.19), sym_13 (0.11) | 8.2% | 8.2% | 6.2%–9.9% | 0.858 | 7.1 | 11 (0.056) |
| 9 | sym_10 (0.18), sym_16 (0.13), sym_08 (0.09) | 11.6% | 11.7% | 7.2%–19.1% | 0.921 | 12.6 | 0 (0.027) |
| 10 | sym_13 (0.26), sym_04 (0.24), sym_09 (0.08) | 10.2% | 10.3% | 6.2%–13.8% | 0.918 | 12.2 | 5 (0.061) |
| 11 | sym_15 (0.27), sym_09 (0.26), sym_31 (0.08) | 15.4% | 15.8% | 11.5%–21.6% | 0.934 | 15.2 | 9 (0.019) |

¹ `1/(1-A[i,i])`, model-implied positions (not lengths of decoded argmax episodes). ² Most likely other row on the next step, with its unconditional transition probability.

Even the closest emission pair (4, 10) has emission JS distance **0.238** and next-symbol TV **0.189**. Its forward and backward routing TVs with the two rows pooled are 0.064 and 0.039; identical modal symbols need not imply interchangeable rows.

### Stability across seeded starts

Each run solves the chosen row-count model from its own initialization. Assignments are aligned with a Hungarian match on cosine similarity between posterior columns. Low-fit solutions are shown as well as the near-optimal basin; agreement is not averaged across unrelated optima.

| Run | Initialization | Steps | Log L deficit | Label agreement | Mean posterior TV | Largest emission TV |
|---:|---|---:|---:|---:|---:|---:|
| 4 | transfer | 972 | 0.00000 | 100.00% | 0.00000 | 0.00000 |
| 14 | merge | 388 | 0.00988 | 97.78% | 0.01866 | 0.02072 |
| 13 | merge | 1000 | 0.37456 | 82.42% | 0.16682 | 0.39658 |
| 11 | merge | 425 | 0.64501 | 82.64% | 0.16076 | 0.40490 |
| 2 | context | 414 | 1.09254 | 90.78% | 0.08518 | 0.12384 |
| 6 | split | 684 | 1.53762 | 73.80% | 0.24756 | 0.51546 |
| 12 | merge | 718 | 6.51125 | 87.30% | 0.11648 | 0.40444 |
| 7 | split | 674 | 6.71080 | 75.43% | 0.23364 | 0.60345 |
| 9 | split | 775 | 7.46726 | 79.35% | 0.19801 | 0.67190 |
| 8 | split | 384 | 7.60226 | 79.41% | 0.19735 | 0.69386 |
| 5 | split | 1000 | 10.99642 | 80.32% | 0.16951 | 0.24221 |
| 10 | split | 534 | 11.34346 | 78.53% | 0.20213 | 0.65550 |
| 3 | random | 1000 | 20.82080 | 69.25% | 0.29812 | 0.61794 |
| 0 | context | 786 | 47.82033 | 69.33% | 0.27680 | 0.57928 |
| 1 | context | 233 | 70.01387 | 66.64% | 0.31776 | 0.68314 |

On development data, 2 of 14 starts finish within one nat of the best fit for this row count. A common initialization path or successful label alignment is not evidence of global identifiability.

## Locked stream: seq_05

These checks use the five-stream fits, not the submitted six-stream refit. Mean log score is a chain-rule likelihood, not a second independent test. The separate repeat check uses 512 simulated sequences of the same length from the frozen selected model and 64 within-stream shuffles preserving the full symbol counts. Intervals are 5th–95th percentiles, pointwise (not simultaneous), without parameter-estimation uncertainty.

| Rows | Mean log score (nats/position, higher is better) |
|---:|---:|
| 1 | -3.19965 |
| 5 | -2.98631 |
| 11 | -2.93375 |
| 12 | -2.93689 |
| 13 | -2.93815 |
| 14 | -2.94157 |

Best checked score is at 11 rows. The selected count is 0.00313 nats/position behind it; the choice is about resolution, not winning a prediction comparison.

For the selected model, shuffling gives median -3.38653 and a 5–95% range [-3.40143, -3.36677] nats/position.

| Lag | Observed same-symbol rate | Simulated HMM: median [5%, 95%] | Shuffled: median [5%, 95%] |
|---:|---:|---:|---:|
| 1 | 0.1049 | 0.1233 [0.1097, 0.1375] | 0.0498 [0.0414, 0.0597] |
| 2 | 0.1134 | 0.1139 [0.1008, 0.1276] | 0.0478 [0.0397, 0.0561] |
| 5 | 0.0873 | 0.0952 [0.0820, 0.1067] | 0.0494 [0.0411, 0.0588] |
| 10 | 0.0691 | 0.0764 [0.0648, 0.0896] | 0.0496 [0.0423, 0.0562] |
| 20 | 0.0567 | 0.0615 [0.0498, 0.0726] | 0.0493 [0.0409, 0.0577] |
| 40 | 0.0514 | 0.0546 [0.0442, 0.0659] | 0.0493 [0.0409, 0.0588] |

Observed repeats exceed the shuffled 95th percentile at lags 1, 2, 5, 10. Outside the HMM simulation band: 1. These summaries do not establish that conditional independence of emissions or geometric durations hold exactly. The common start distribution is especially weakly informed (six starts).

## Numerical verification and replay

The fitter uses scaled and blocked forward/backward recurrences and EM. A two-stream exhaustive enumeration test discriminates exact pair posteriors from products of adjacent marginals. After writing the files, a separate chronological implementation reloads the parameters and replays every position without using the optimizer’s block code.

| Check | Result |
|---|---:|
| Normalization max abs error: A | 3.331e-16 |
| Normalization max abs error: B | 2.220e-16 |
| Normalization max abs error: pi | 2.220e-16 |
| Normalization max abs error: weights | 3.220e-15 |
| Normalization max abs error: neighbor conditional | 2.220e-16 |
| Normalization max abs error: neighbor joint | 0.000e+00 |
| pair replay max abs | 9.095e-12 |
| pair mass abs error | 0.000e+00 |
| pair endpoint marginals max abs | 6.821e-13 |
| pair fractions max abs | 0.000e+00 |
| pair conditional max abs | 0.000e+00 |
| trajectory replay max abs | 1.399e-14 |
| likelihood replay abs error | 0.000e+00 |
| stream metrics max abs | 7.105e-15 |
| positions replayed | 11935 |
| within-stream pairs | 11929 |
| label mismatch count | 0 |
| A fixed-point max abs | 4.670e-06 |
| B fixed-point max abs | 2.419e-06 |
| pi fixed-point max abs | 3.313e-06 |
| winner final relative gain | 9.926e-10 |
| trace restarts | 15 |

Neighbor weights sum to the number of within-stream adjacent pairs; out- and in-marginals match sums of position weights with last and first positions excluded, respectively. Label rule is pointwise argmax (lowest row on ties), in ascending `global_index` order. Row IDs use ascending modal symbol, breaking ties by descending modal probability.

The exact CSV metric definitions are in `design.md`. Refit with `/opt/task-env/bin/python analysis.py --out results` (fixed seeds, four restart workers by default). Replay without refitting with `/opt/task-env/bin/python analysis.py --out results --verify-only`.

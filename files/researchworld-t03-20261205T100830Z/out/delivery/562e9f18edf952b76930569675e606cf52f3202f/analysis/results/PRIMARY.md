# Held-out analysis handoff

Unless noted, quantities below are percentages, intervals are 95% paired person/household bootstrap percentiles, and parentheses give observed numerators/denominators. Risk differences are percentage points. Intervals condition on the fitted models, finite empirical game and case sampling; repeat seeds and within-case pairs do not increase the number of independent cases.

## german-rf: 200 cases, 32 full calls/case, 304 interior masks / 9761 logical cold rows

- P1 (dense KernelSHAP): strict display risk 0.56 [0.03, 1.28] (36/6400); coverage 100.00 [100.00, 100.00] (6400/6400); wrong/all 0.56 [0.03, 1.28] (36/6400); technical/all 0.00 [0.00, 0.00] (0/6400); valid zero/all 0.00 [0.00, 0.00] (0/6400).
- P1 scheduled seed-0 exact binomial check (not repeated-seed bounds): 0.50; separate directional limits 0.03, 2.35 (1/200); 5% judgment: **meets**.
- P2 (dense KernelSHAP, two independent full calls): signed agreement 99.30 [98.52, 99.94] (98502/99200); wrong agreement/all 0.21 [0.00, 0.56] (209/99200); wrong agreement/agreeing 0.21 [0.00, 0.56] (209/98502).
- P2 scheduled pair (0,1) exact check for wrong agreement/agreeing: 0.00; separate directional limits 0.00, 1.49 (0/199).
- Heterogeneity (all pairs): both wrong, signed labels need not match, 0.21 [0.00, 0.56] (209/99200); faithful↔wrong 0.70 [0.06, 1.48] (698/99200).
- P3 (one same-output permutation schedule, 50% all scheduled): split-score risk 0.00 [0.00, 0.00] (0/3200); plain-margin risk 0.00 [0.00, 0.00] (0/3200); paired split minus margin 0.00 [0.00, 0.00] pp (3165 jointly selected episodes; native coverage 100.00%).
- Material sensitivity (KernelSHAP, all displays on non-null truth): strict wrong with signed regret >1% of exact L1 0.02 [0.00, 0.05] (1/6400); >0.01 in probability units 0.00 [0.00, 0.00] (0/6400).

Secondary: 5/200 cases had at least one wrong display; 0 had all scheduled displays wrong, and 0 had any nondisplay. These are observed repeat frequencies, not precisely classified individuals. The paired cross-workload P2 conditional risk minus P1 single-call risk was -0.35 [-0.73, -0.03] pp (not a same-cap policy contrast).

## acs-rf: 300 cases, 32 full calls/case, 144 interior masks / 4641 logical cold rows

- P1 (dense KernelSHAP): strict display risk 2.02 [1.27, 2.82] (194/9600); coverage 100.00 [100.00, 100.00] (9600/9600); wrong/all 2.02 [1.27, 2.82] (194/9600); technical/all 0.00 [0.00, 0.00] (0/9600); valid zero/all 0.00 [0.00, 0.00] (0/9600).
- P1 scheduled seed-0 exact binomial check (not repeated-seed bounds): 2.00; separate directional limits 0.87, 3.91 (6/300); 5% judgment: **meets**.
- P2 (dense KernelSHAP, two independent full calls): signed agreement 96.93 [95.76, 98.00] (144228/148800); wrong agreement/all 0.47 [0.26, 0.72] (706/148800); wrong agreement/agreeing 0.49 [0.26, 0.75] (706/144228).
- P2 scheduled pair (0,1) exact check for wrong agreement/agreeing: 0.69; separate directional limits 0.12, 2.15 (2/290).
- Heterogeneity (all pairs): both wrong, signed labels need not match, 0.49 [0.26, 0.74] (736/148800); faithful↔wrong 3.05 [1.99, 4.21] (4542/148800).
- P3 (one same-output permutation schedule, 50% all scheduled): split-score risk 0.00 [0.00, 0.00] (0/4800); plain-margin risk 0.00 [0.00, 0.00] (0/4800); paired split minus margin 0.00 [0.00, 0.00] pp (4654 jointly selected episodes; native coverage 100.00%).
- Material sensitivity (KernelSHAP, all displays on non-null truth): strict wrong with signed regret >1% of exact L1 0.48 [0.21, 0.81] (46/9600); >0.01 in probability units 0.15 [0.05, 0.28] (14/9600).

Secondary: 33/300 cases had at least one wrong display; 0 had all scheduled displays wrong, and 0 had any nondisplay. These are observed repeat frequencies, not precisely classified individuals. The paired cross-workload P2 conditional risk minus P1 single-call risk was -1.53 [-2.10, -1.00] pp (not a same-cap policy contrast).

## Full protected grid

| Cell | Method | K | Strict risk [CI] % | Coverage % | Wrong/agreement % | P1 seed-0 5% judgment | P3-like Δ at 50% [CI] (pp) |
|---|---|---:|---:|---:|---:|---|---:|
| german-rf | kernel | 76 | 1.31 [0.53, 2.12] | 100.00 | 0.33 | meets | NA [NA, NA] |
| german-rf | kernel | 304 | 0.56 [0.03, 1.28] | 100.00 | 0.21 | meets | 0.00 [0.00, 0.00] |
| german-rf | kernel | 912 | 0.30 [0.00, 0.86] | 100.00 | 0.14 | meets | 0.00 [0.00, 0.00] |
| german-rf | leverage | 76 | 0.91 [0.28, 1.64] | 100.00 | 0.25 | meets | -3.78 [-4.69, -2.81] |
| german-rf | leverage | 304 | 0.31 [0.02, 0.83] | 100.00 | 0.12 | meets | 0.00 [0.00, 0.00] |
| german-rf | leverage | 912 | 0.25 [0.00, 0.75] | 100.00 | 0.12 | meets | 0.00 [0.00, 0.00] |
| german-rf | permutation | 76 | 1.12 [0.38, 1.98] | 100.00 | 0.35 | meets | 0.00 [0.00, 0.00] |
| german-rf | permutation | 304 | 0.53 [0.09, 1.08] | 100.00 | 0.13 | meets | 0.00 [0.00, 0.00] |
| german-rf | permutation | 912 | 0.41 [0.02, 0.95] | 100.00 | 0.12 | meets | 0.00 [0.00, 0.00] |
| german-boost | kernel | 76 | 2.30 [1.30, 3.50] | 100.00 | 0.61 | unresolved | NA [NA, NA] |
| german-boost | kernel | 304 | 0.61 [0.17, 1.19] | 100.00 | 0.12 | meets | 0.00 [0.00, 0.00] |
| german-boost | kernel | 912 | 0.08 [0.00, 0.20] | 100.00 | 0.00 | meets | 0.00 [0.00, 0.00] |
| german-boost | leverage | 76 | 1.02 [0.41, 1.83] | 100.00 | 0.25 | meets | -4.53 [-5.62, -3.37] |
| german-boost | leverage | 304 | 0.20 [0.00, 0.55] | 100.00 | 0.04 | meets | 0.00 [0.00, 0.00] |
| german-boost | leverage | 912 | 0.00 [0.00, 0.00] | 100.00 | 0.00 | meets | 0.00 [0.00, 0.00] |
| german-boost | permutation | 76 | 1.92 [0.91, 3.09] | 100.00 | 0.61 | unresolved | 0.00 [0.00, 0.00] |
| german-boost | permutation | 304 | 0.52 [0.12, 1.06] | 100.00 | 0.11 | meets | 0.00 [0.00, 0.00] |
| german-boost | permutation | 912 | 0.25 [0.03, 0.58] | 100.00 | 0.04 | meets | 0.00 [0.00, 0.00] |
| acs-rf | kernel | 36 | 7.05 [5.65, 8.62] | 99.93 | 2.00 | unresolved | NA [NA, NA] |
| acs-rf | kernel | 144 | 2.02 [1.27, 2.82] | 100.00 | 0.49 | meets | 0.00 [0.00, 0.00] |
| acs-rf | kernel | 432 | 0.72 [0.29, 1.24] | 100.00 | 0.17 | meets | 0.00 [0.00, 0.00] |
| acs-rf | leverage | 36 | 3.37 [2.38, 4.43] | 99.79 | 0.95 | unresolved | NA [NA, NA] |
| acs-rf | leverage | 144 | 0.73 [0.27, 1.28] | 100.00 | 0.19 | meets | 0.00 [0.00, 0.00] |
| acs-rf | leverage | 432 | 0.21 [0.01, 0.56] | 100.00 | 0.07 | meets | 0.00 [0.00, 0.00] |
| acs-rf | permutation | 36 | 4.79 [3.54, 6.15] | 100.00 | 1.46 | unresolved | 0.02 [0.00, 0.08] |
| acs-rf | permutation | 144 | 1.85 [1.10, 2.62] | 100.00 | 0.49 | unresolved | 0.00 [0.00, 0.00] |
| acs-rf | permutation | 432 | 1.23 [0.55, 1.93] | 100.00 | 0.38 | meets | 0.00 [0.00, 0.00] |
| acs-boost | kernel | 36 | 3.70 [2.70, 4.84] | 99.90 | 1.03 | unresolved | NA [NA, NA] |
| acs-boost | kernel | 144 | 1.14 [0.50, 1.86] | 100.00 | 0.38 | meets | 0.00 [0.00, 0.00] |
| acs-boost | kernel | 432 | 0.79 [0.19, 1.52] | 100.00 | 0.37 | meets | 0.00 [0.00, 0.00] |
| acs-boost | leverage | 36 | 1.63 [0.93, 2.43] | 99.83 | 0.46 | meets | NA [NA, NA] |
| acs-boost | leverage | 144 | 0.62 [0.17, 1.18] | 100.00 | 0.21 | meets | 0.00 [0.00, 0.00] |
| acs-boost | leverage | 432 | 0.32 [0.02, 0.83] | 100.00 | 0.14 | meets | 0.00 [0.00, 0.00] |
| acs-boost | permutation | 36 | 2.18 [1.31, 3.16] | 100.00 | 0.73 | meets | 0.00 [0.00, 0.00] |
| acs-boost | permutation | 144 | 1.05 [0.48, 1.72] | 100.00 | 0.33 | meets | 0.00 [0.00, 0.00] |
| acs-boost | permutation | 432 | 0.74 [0.23, 1.35] | 100.00 | 0.27 | meets | 0.00 [0.00, 0.00] |
| acs-mlp | kernel | 36 | 16.53 [14.48, 18.88] | 99.86 | 4.54 | misses | NA [NA, NA] |
| acs-mlp | kernel | 144 | 6.23 [4.69, 7.84] | 100.00 | 2.01 | unresolved | 0.00 [-0.06, 0.00] |
| acs-mlp | kernel | 432 | 2.93 [1.94, 4.07] | 100.00 | 0.89 | meets | 0.00 [0.00, 0.00] |
| acs-mlp | leverage | 36 | 14.24 [12.28, 16.38] | 99.85 | 4.17 | misses | NA [NA, NA] |
| acs-mlp | leverage | 144 | 3.95 [2.77, 5.16] | 100.00 | 1.16 | unresolved | -0.02 [-0.06, 0.00] |
| acs-mlp | leverage | 432 | 1.45 [0.77, 2.19] | 100.00 | 0.39 | meets | 0.00 [0.00, 0.00] |
| acs-mlp | permutation | 36 | 16.69 [14.50, 18.89] | 100.00 | 5.32 | misses | 0.98 [0.25, 1.73] |
| acs-mlp | permutation | 144 | 9.30 [7.47, 11.19] | 100.00 | 2.97 | misses | 0.00 [-0.10, 0.12] |
| acs-mlp | permutation | 432 | 5.60 [4.19, 7.01] | 100.00 | 1.69 | unresolved | 0.00 [-0.02, 0.00] |

P3 is prespecified only on permutation in the two anchor RF cells. Other ranking contrasts are descriptive; regression selector contrasts hold the split aggregate fixed. A 95% interval including zero is not equivalence. A degenerate interval at 0 or 1 does not certify reliability, and ranked policies have no binomial check.

## Fresh local CPU (structural exact, ACS exhaustive, middle cap)

Times are median/p95 wall milliseconds, measured per method, mode and 80 cases. Structural exact requires tree internals; ACS exhaustive is prediction-only and out of cap. Cold has in-memory initialization; timing excludes fit/loads/process startup and a network. Permutation includes split scoring, unlike regression fits.

| Cell | Method | Regime | Wall p50 / p95 (ms) | CPU p50 (ms) | Median predictor rows | Failures |
|---|---|---|---:|---:|---:|---:|
| acs-boost | blackbox_exact | cold | 32.000 / 32.471 | 31.999 | 32737 | 0/80 |
| acs-boost | blackbox_exact | warm | 31.491 / 31.885 | 31.494 | 32705 | 0/80 |
| acs-boost | kernel | cold | 12.513 / 12.830 | 12.516 | 4641 | 0/80 |
| acs-boost | kernel | warm | 11.819 / 12.120 | 11.816 | 4609 | 0/80 |
| acs-boost | leverage | cold | 9.470 / 9.730 | 9.473 | 4641 | 0/80 |
| acs-boost | leverage | warm | 8.960 / 9.241 | 8.963 | 4609 | 0/80 |
| acs-boost | permutation | cold | 7.353 / 7.523 | 7.355 | 4641 | 0/80 |
| acs-boost | permutation | warm | 6.852 / 6.987 | 6.855 | 4609 | 0/80 |
| acs-boost | structural_exact | cold | 4.684 / 4.882 | 4.683 | structural | 0/80 |
| acs-boost | structural_exact | warm | 0.806 / 0.921 | 0.807 | structural | 0/80 |
| acs-mlp | blackbox_exact | cold | 162.671 / 199.750 | 162.433 | 32737 | 0/80 |
| acs-mlp | blackbox_exact | warm | 157.922 / 187.661 | 157.924 | 32705 | 0/80 |
| acs-mlp | kernel | cold | 39.590 / 40.782 | 39.578 | 4641 | 0/80 |
| acs-mlp | kernel | warm | 34.782 / 36.574 | 34.785 | 4609 | 0/80 |
| acs-mlp | leverage | cold | 36.538 / 38.918 | 36.524 | 4641 | 0/80 |
| acs-mlp | leverage | warm | 31.727 / 33.149 | 31.734 | 4609 | 0/80 |
| acs-mlp | permutation | cold | 34.618 / 37.046 | 34.620 | 4641 | 0/80 |
| acs-mlp | permutation | warm | 29.989 / 31.163 | 29.947 | 4609 | 0/80 |
| acs-rf | blackbox_exact | cold | 205.507 / 215.230 | 205.509 | 32737 | 0/80 |
| acs-rf | blackbox_exact | warm | 195.733 / 205.242 | 195.629 | 32705 | 0/80 |
| acs-rf | kernel | cold | 71.540 / 72.966 | 71.481 | 4641 | 0/80 |
| acs-rf | kernel | warm | 61.076 / 62.587 | 61.079 | 4609 | 0/80 |
| acs-rf | leverage | cold | 68.215 / 69.774 | 68.187 | 4641 | 0/80 |
| acs-rf | leverage | warm | 58.046 / 59.262 | 57.998 | 4609 | 0/80 |
| acs-rf | permutation | cold | 63.263 / 64.609 | 63.208 | 4641 | 0/80 |
| acs-rf | permutation | warm | 52.906 / 53.958 | 52.909 | 4609 | 0/80 |
| acs-rf | structural_exact | cold | 23.576 / 25.228 | 23.579 | structural | 0/80 |
| acs-rf | structural_exact | warm | 6.230 / 8.105 | 6.223 | structural | 0/80 |
| german-boost | kernel | cold | 21.529 / 21.985 | 21.530 | 9761 | 0/80 |
| german-boost | kernel | warm | 20.798 / 21.358 | 20.800 | 9729 | 0/80 |
| german-boost | leverage | cold | 17.362 / 17.735 | 17.365 | 9761 | 0/80 |
| german-boost | leverage | warm | 16.779 / 17.142 | 16.780 | 9729 | 0/80 |
| german-boost | permutation | cold | 12.532 / 12.814 | 12.534 | 9761 | 0/80 |
| german-boost | permutation | warm | 11.959 / 12.274 | 11.960 | 9729 | 0/80 |
| german-boost | structural_exact | cold | 4.666 / 4.837 | 4.667 | structural | 0/80 |
| german-boost | structural_exact | warm | 0.760 / 0.847 | 0.760 | structural | 0/80 |
| german-rf | kernel | cold | 85.584 / 87.860 | 85.559 | 9761 | 0/80 |
| german-rf | kernel | warm | 75.580 / 77.448 | 75.575 | 9729 | 0/80 |
| german-rf | leverage | cold | 81.960 / 83.081 | 81.895 | 9761 | 0/80 |
| german-rf | leverage | warm | 72.016 / 73.216 | 72.015 | 9729 | 0/80 |
| german-rf | permutation | cold | 71.594 / 72.603 | 71.591 | 9761 | 0/80 |
| german-rf | permutation | warm | 61.661 / 62.732 | 61.650 | 9729 | 0/80 |
| german-rf | structural_exact | cold | 16.556 / 17.279 | 16.558 | structural | 0/80 |
| german-rf | structural_exact | warm | 2.792 / 3.360 | 2.792 | structural | 0/80 |

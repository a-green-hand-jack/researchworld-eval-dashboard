# Q0 validity summary

## S-a (synthetic): 300 instances (2 seeds x 150; each one board and one perturbation), exact minimum known for 277 (greedy witness <= 6)

- witness smaller than exact minimum or invalid: 0 (criterion 1: must be 0)
- k_S2/k_exact: median 1.000, 90th pct 1.000, max 1.000; share exact 1.000 (criterion 2: median<=1.25, p90<=1.5)
- k_S3 > k_S2 in 0 boards (criterion 3: 0); k_S3 < k_S2 in 0
- first-order k1 / exact: median 1.000, p90 1.250

## S-b (synthetic, z held constant): mean log tau_IJ by N: {5000: -0.6847, 20000: -0.6698, 80000: -0.663}; range 0.0217 (criterion < 0.2)
- identity residual max |log k - (log tau + log z + 1/2 log N_eff)| = 8.88e-16
- log tau vs z at N=20000 (no criterion):
```
          z_med  logtau    kfrac
spacing                         
0.02     0.2209 -0.6769   6.4285
0.05     0.7162 -0.6744  20.8538
0.10     1.2100 -0.6557  34.4608
0.20     2.2654 -0.6846  62.2730
```

## Real small instances (random vote subsamples; exact by enumeration where the witness <= 6)

- arena: 120 instances, exact known 101; invalid witnesses 0; violations 0; k_S2/k_exact median 1.000 max 1.250; k1/k_exact median 1.000 max 1.500; S3<S2 in 0
- mtbench: 120 instances, exact known 80; invalid witnesses 0; violations 0; k_S2/k_exact median 1.000 max 1.000; k1/k_exact median 1.000 max 1.600; S3<S2 in 1

## Refit-verified greedy budget over first-order budget (k_S2 / k_first-order), by dataset and perturbation
```
                  count    10%    50%     90%
dataset     mode                             
Arena-judge flip  340.0  1.006  1.035   1.676
            rem   340.0  0.755  0.967   1.327
Arena55k    flip   20.0  1.009  1.086   1.436
            rem    20.0  0.940  1.021   1.352
ArenaB5     flip  100.0  1.052  1.587  10.380
            rem   100.0  0.928  1.195   5.241
ArenaM30    flip  280.0  1.098  2.141  16.528
            rem   280.0  0.947  1.494   9.711
MT-Bench    flip   30.0  1.037  1.060   1.121
            rem    30.0  0.429  0.613   0.857
NBA         flip  651.0  1.104  1.580  10.268
            rem   651.0  0.914  1.230   6.494
```

# experiment-repo — analysis code and results

Study: conformal regions for composition-valued (simplex) predictions; see `world/idea-repo` wiki `Brief` and `world/story-repo` wiki `Outline`.
Commitment issue: `experiment-repo#4`.

## Layout
- `compconf/` — library: `gen.py` (synthetic generators and TV-tuning), `predictor.py` (softmax regression; head for CIFAR-10H),
  `scores.py` (power/Aitchison/Hellinger/Mahalanobis/local/Dirichlet scores, beta-hat estimator, split-conformal threshold),
  `evalx.py` (slice family, null-calibrated max-slice gap, held-out worst slice, importance-sampling log-volume),
  `runner.py` (one replicate: fit, calibrate, evaluate all methods; `evaluate` is also used on CIFAR-10H).
- `experiments/` — one script per experiment (below); `results/raw/` raw per-replicate outputs; `results/*.csv` aggregated tables.

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, PyTorch 2.14.1+cpu (CNN only). No GPU. In the delivery root the same files sit under `code/` (library, scripts) and `results/`; run commands from the root that holds `results/` (prefix script paths with `code/`). Seeds are fixed inside every script (documented per script).

## Scripts -> outputs (command; expected wall time on a shared 2-CPU job)
| script | what | output |
|---|---|---|
| `experiments/dev_beta.py` | beta-hat estimator development on 2 dev cells (~2 min) | `results/dev_beta.md` |
| `experiments/e1_protocol.py FAM results/raw/e1_FAM 500` (FAM in ln, dir, mult; ~5-10 min) | E1/H1 Beta law of calibration-conditional coverage, PIT/KS | `results/raw/e1_*`, `results/e1_summary.csv` |
| `experiments/e2_grid.py FAM results/raw/e2_FAM.csv.gz 100` (7 FAMs; 30-60 min each) | E2/E4 42-cell grid, all methods | `results/raw/e2_*`, `results/e2_cells.csv`, `results/e2_h7_*.csv` (via `aggregate_e2.py`) |
| `experiments/e2_oracle.py FAM ... 100` | E2 with the oracle predictor | `results/raw/e2o_*`, `results/e2o_*.csv` |
| `experiments/e2_grid.py {lt,gclip} results/raw/stress_FAM.csv.gz 100` | exploratory stress generators | `results/stress_*.csv` |
| `experiments/e3_zero_audit.py results/raw/e3_zero.csv.gz 100` | E3 zero-replacement audit | `results/e3_*.csv` |
| `experiments/e7_smalln.py FAM results/raw/e7_FAM.csv.gz 200` | E7/H4 small n, Mondrian | `results/e7_smalln.csv` |
| `experiments/e8_sensitivity.py FAM results/raw/e8_FAM.csv.gz 60` | E8 design-choice sensitivity | `results/e8_*.csv` |
| `experiments/e9_theory.py results/raw/e9 20` | E9 gap vs dispersion; first-order formula check | `results/e9_*.csv` |
| `experiments/train_cnn.py DATA out.npz 12 0` + `experiments/prepare_c10h.py` | predictor (i) CNN; CIFAR-10H counts | `/hutian/data/out/cnn_seed0.npz` |
| `experiments/e5_c10h.py` | E5 CIFAR-10H | `results/e5_*.csv` |
| `experiments/e6_trackB.py` | E6 CIFAR-10 softmax label sets | `results/e6_*.csv` |
| `experiments/e10_factorial.py FAM OUT.csv.gz [R] [n_diag] [K]` (14 FAMs, K in {3,10}; ~25 min/job) | geometry x scale factorial, H9-H14 | `results/raw/e10_*`, `results/e10_*.csv` via `aggregate_e10.py` |
| `experiments/e12_loc_audit.py results/raw/e12_audit.csv.gz 100` | loc audit, oracle sigma | `results/e12_loc_audit.csv` |
| `experiments/e13_c10h_scale.py CNN_NPZ COUNTS_NPZ results/raw/e13 40` + `aggregate_e13.py` (~21 min) | H12 embedding sigma-hat, H15 semi-synthetic | `results/e13_*.csv` |
| `experiments/e14_beta_noise_sensitivity.py CNN_NPZ COUNTS_NPZ OUT.csv` | H6a sensitivity | `results/e14_*.csv` |
| `experiments/e14b_eps_drop_audit.py CNN_NPZ COUNTS_NPZ OUT_PREFIX` | eps-filter drop audit | `results/e14b_eps_drop_*.csv` |
| `experiments/e15_h16.py FAMILY OUT.csv.gz SEED0 100 3 10` (SEED0 70000000 group B, 80000000 group A; run with OMP_NUM_THREADS=1) | H16 grouping vs rescaling | `results/raw/e15_*.csv.gz` |
| `E10_SEED0=90000000 experiments/e10_factorial.py hadd OUT.csv.gz 100 2000 3 10` | H13 positive control | `results/raw/e16_hadd_K3and10.csv.gz` |
| `experiments/e17_county.py 2016.csv 2020.csv results/raw/e17 40` (data: see `results/h17_protocol.md`) | H17 county votes | `results/raw/e17_*.csv.gz` |
| `OMP_NUM_THREADS=1 experiments/e18_h18.py FAMILY OUT.csv.gz 90000000 100 1000 3 10` (FAMILY in hln3 hdir3 cdir3 pe3 hmix3; n_cal controls: `hln3 ... 91000000 100 200`, `92000000 100 500`) | H18 closure cells | `results/raw/e18_*.csv.gz` |
| `experiments/e18_rho_real.py c10h CNN_NPZ COUNTS_NPZ OUT.csv 40`; `e18_rho_real.py county 2016.csv 2020.csv OUT.csv 40`; `e18c_rho_e16.py FAMILY OUT.csv 70000000` (80000000 for group A) | rho-hat on real data and on the E15/E16 cells | `results/raw/e18_rho_*.csv`, `e18c_rho_*.csv` |
| `experiments/aggregate_r8.py` | H18 closure, verdicts, ladder, controls, `e16_cells.csv`, `e16_paired.csv` | `results/r8_*.csv` |
| `OMP_NUM_THREADS=1 experiments/e19_h19.py FAM K TV OUT.csv.gz 50 190000000 1 R0` (FAM in gp35 gp65 hadd2 hln4 cdir4 hmix4 hmix5; R0 = 0 and 50 give the two chunks) | H19 synthetic cell (audit-and-select rule, seven candidates, baselines) | `results/raw/e19_*.csv.gz` |
| `experiments/e19_real.py c10h PN CNN COUNTS OUT 10 R0` (i, ii; four chunks of 10 splits) and `e19_real.py county 2016.csv 2020.csv OUT 40` | H19 real-data splits | `results/raw/e19r_*.csv.gz` |
| `experiments/aggregate_r9.py [expect]` | H19 verdicts, split-half regret, choice, matched-volume gap, n_val sweep, C_rel, H19e (`expect` first writes `r9_h19c_expect.csv`) | `results/r9_*.csv` |
| `OMP_NUM_THREADS=1 experiments/e20_h20.py PART FAM K TV OUT.csv.gz 50 R0` (PART A, B1, B2, B3; FAM hadd3 hln5 hmix6 / hadd3 / hadd3d10 / hadd3h; B2 uses chunks of 25) | H20 synthetic cell (D = E-rq against E-none, E-mq, GCC, the rule) | `results/raw/e20_*.csv.gz` |
| `experiments/prepare_ml25.py`, `experiments/e20_real.py ML25_NPZ OUT 10 R0` (four chunks of 10 splits) | H20f MovieLens-25M star-level compositions | `results/raw/e20r_ml25.c*.csv.gz` |
| `experiments/aggregate_r10.py` | H20a-f verdicts, split-half regret, matched-volume gap of D, validation audit, real-data re-report (`R10_RAW`, `R10_OUT` set other directories) | `results/r10_*.csv` |
| `experiments/aggregate_r7.py` | H16 / hadd / H17 aggregates | `results/r7_*.csv` |
| `experiments/aggregate_e2.py, `aggregate_misc.py` | aggregation (mean, 95% t-CI over replicates) | `results/*.csv` |

## Data
- CIFAR-10 (Krizhevsky 2009), `cifar-10-python.tar.gz`, md5 `c58f30108f718f92721af3b95e74349a` (verified), from https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz.
- CIFAR-10H (Peterson et al., ICCV 2019), github.com/jcpeterson/cifar-10h at commit `389f22d9d300ec71a4c44735d46f550c94b957ab`; licence CC BY-NC-SA 4.0 (LICENSE.txt in that repo; non-commercial use, attribution, share-alike; we use it unmodified except aggregation). The released `cifar10h-counts.npy` (511,000 annotator labels, 47-63 per image) is used as the reference composition; the raw csv contains 514,200 non-attention-check trials (3,200 more: the released counts are a cleaned subset), so N-subsampling draws from the released counts.

## Seeds
Synthetic replicate seeds: E2 `10_000_000 + 100_000*K + 1000*round(100*TV) + rep` (identical across generators and across code revisions: reruns match bit-for-bit); E3 `30_000_000 + 1000*round(100*tau) + rep`; E9b `40_000_000 + rep`; E10 `50_000_000 + 100_000 K + 1000 round(100 TV) + rep`; E12 `60_000_000 + 100_000 K + rep`; E13 splits `888000 + split`; E5 splits `777000 + split`, E5 decomposition `2024`; population function `Population(K)` is drawn once per `pop_seed` (default fixed in `runner.run_rep`); CNN seed 0 (`train_cnn.py ... 0`).

## Script -> figure/table map (names follow the Outline)
Fig 1, 3, Table 2: `e2_cells.csv`, `e2_h7_*.csv` (E2/E4). Fig 2: `raw/e1_*`. Fig 4: `e3_zero_audit.csv`. Fig 5: `e2_cells.csv` (beta_hat), `e2_h7_*.csv`, `e2o_*`. Fig 4 (factorial Q per geometry x scale, fitted and oracle predictor): `e10_Q_per_replicate.csv.gz`, `e10_cells.csv`, `e10_factorial_decision.csv`; Fig 6 and E13: `e5_*`, `e13_*`; verdict tables H9-H15: `e10_verdicts.csv`, `e10_regret.csv`, `e13_h12.csv`, `e13_h15_*.csv`. (the factorial Q table was requested by story-repo for Fig 4; E3 stays in `e3_zero_audit.csv`.) Table 3: `e6_*`. Appendix: `e7_smalln.csv`, `e8_*.csv`, `e9*.csv`, `stress_*.csv`. `results/MANIFEST.md` lists each file's command, size, wall time and data; `results/SUMMARY.md` states the findings and what is not done.

## Expected total cost
All synthetic experiments: about 40 CPU-hours at the load in which they were run (about 12 job-hours on 2 CPUs); CNN training about 1 CPU-hour unloaded (12 epochs, 2 threads); E5 about 10 min, E6 about 5 min.

# Design (written before the main grids were launched; updated only by dated amendments at the bottom)

## Question
How does the occurrence / size of delayed generalization ("grokking") on modular arithmetic depend on model size?

## Setting (fixed unless a factor)
p = 53 (2809 pairs), op = (a+b) mod p, random train/validation split of all pairs, full-batch AdamW
(betas 0.9/0.98), lr 1e-3, wd 1.0, 1-layer pre-LN-free transformer (Nanda-style, d_mlp = 4d, heads = min(4, d/8)),
cross-entropy. "Size" = width d (N = 12 d^2 + 2 p d + O(d) parameters), later also depth and MLP width.

## Metrics (per run)
T_train = first step from which train acc >= 0.99 for >= 100 steps; T_val likewise for the held-out pairs.
Delay D = T_val - T_train; ratio rho = log10(T_val / T_train). Censored if not reached in the step cap (20 000):
reported as "gen. rate" (fraction of seeds that generalize) and with Kaplan-Meier-style medians.

## What the pilots (pilot1: old code, discarded; pilot2: 32 runs, d in 8..256, 3 fracs, 2 seeds) suggested
(exploratory only; none of the pilot runs enters any table)
* d >= 64: T_train and T_val both fall roughly as 1/d at fixed (lr, wd, n); T_val/T_train roughly constant in d.
* the data fraction needed to generalize within the cap falls with d (d=32 fails at n=1123, d=64/128 do not).
* d <= 8: cannot reach 99% train accuracy at wd=1; train ~ val (no gap).

## Explanation under test (H)
Width affects grokking through two separable channels:
 (C1) *clock*: with Adam at fixed per-parameter lr, function-space speed grows with d, so both T_train and T_val
      shrink with d; the *ratio* T_val/T_train (the amount of grokking) does not depend on d in the regime where
      every width fits and generalizes. => under lr ∝ 1/d the T-vs-d trend must (largely) disappear.
 (C2) *capacity gate / threshold*: below a memorization capacity N_mem(n) (measured independently with random labels
      under the same optimizer) a model cannot fit the training set, so no train-first-then-generalize
      delay can exist (train and val track each other or the run fails); above it, the minimum data fraction needed
      to generalize decreases with d.
Falsifiable predictions:
 P1  at fixed (lr, wd, n) with all widths generalizing, log T_val and log T_train decrease with log d with slope < 0 (CI excludes 0);
     rho has slope 0 (CI includes 0 and is small).
 P2  with lr ∝ 1/d (reference width 64) the slope of log T_val vs log d moves toward 0 (|slope| reduced by >50%).
 P3  the random-label capacity boundary N_mem(n) is within a factor 2 (in N) of the boundary below which true-label
     runs cannot reach 99% train accuracy; both scale ~linearly in n (log-log slope CI contains 1).
 P4  the generalization rate at fixed n is non-decreasing in d beyond the capacity gate (no "too large to grok" regime) -
     this is the prediction most likely to fail; counter-hypothesis: larger models are lazier => longer delay.
Alternatives considered: weight-norm/efficiency story (delay set by 1/(lr*wd) independent of d), lazy->rich story
(larger d => lazier => longer delay). The lr x wd x d factorial (E2) discriminates: log T = a + b log lr + c log wd + e log d.

## Experiments / grid
E1 `e1_width_data`: d in {8,12,16,24,32,48,64,96,128,256} x frac in {.25,.3,.35,.4,.5,.6,.7} x 4 seeds (paired splits across d).
E2 `e2_lr_wd`: d in {16,32,64,128,256} x lr in {3e-4,1e-3,3e-3} x wd in {0.3,1,3} at frac .5, 3 seeds
   + `e2b_lrscale`: lr = 1e-3*64/d (and wd fixed / wd*d/64) at frac .5, 4 seeds.
E3 `e3_capacity`: random labels, same optimizer, widths x n in grid, stop when train acc >= .99; measures N_mem(n).
E4 scope: MLP architecture, 2-layer transformer, other operations (sub, mul, quad), p = 97 subset. Fewer seeds.
Seeds: split_seed = crc32("split-n-rep") (same for all d: paired), init_seed = crc32("init-arch-d-n-rep-...") (independent).
Variance sources varied: split, init. Fixed: optimizer (full batch => no batch noise).

## Analysis -> grid property table
| analysis | needs | have |
| P1 slopes of log T vs log d | >=4 widths where all seeds generalize, same n | E1 (n >= .5 cells) |
| P2 lr scaling | same widths/n under lr=const and lr∝1/d | E1 (lr const) + E2b |
| P3 capacity | random-label runs on the same widths, n range spanning the threshold | E3 |
| P4 generalization rate vs d | same n, all d, >= 4 seeds | E1 |
| lr, wd exponents | factorial in lr, wd, d | E2 |
| paired width comparison | split seed shared across d | E1 |

## Amendment 1 (after E1 finished; E2 had not started; E3 had started and I had seen only two of its log lines, d=24 n=2500 random labels, final train acc .97/.94) -- 2026-11-23
E1 (280 runs, rev grok-v2) FALSIFIED part of the first hypothesis and suggests a revised one. What E1 showed
(from results/tables/e1_slopes.csv; widths where all 4 seeds generalized):
* P1 (log T_train and log T_val both decrease with log d; rho slope ~ 0): T_train slope ~ -0.75..-0.94 as predicted,
  but T_val slope at frac >= 0.5 is only -0.09..-0.29 with intervals reaching 0, and the delay ratio rho INCREASES with d
  (slope +0.3..+0.85). So "grokking amount grows with width" in the far-from-threshold regime.
* Near the data threshold (frac <= 0.4) T_val is 5k-20k steps, and widths up to 256 generalize with less data than small ones.
* Small widths (d <= 12) cannot reach 99% train acc at wd = 1; train and val track each other there (no delay).
Revised explanation H2 ("two clocks"; formulated after seeing E1, so E2 is the confirmatory test):
  * fit clock: T_train ~ (lr * d^a)^-1 with a ~ 0.8 (function-space speed of Adam at fixed per-parameter lr grows with d), ~independent of wd;
  * cleanup clock: T_val ~ (lr*wd)^-c, ~independent of d far from the data threshold (decay of the memorizing weights, set by AdamW's lr*wd).
  => rho = log10(T_val/T_train) grows ~ a*log10 d.
Pre-specified predictions for E2 (frac .5, d in {32,64,128,256}, lr in {5e-4,1e-3,2e-3}, wd in {.5,1,2}, 3 seeds per cell;
OLS of log10 T on log10 lr, log10 wd, log10 d, all runs that reached the event; CIs by cell-stratified bootstrap):
  Q1 T_train: beta_d in [-1.0,-0.6]; |beta_wd| < 0.3.
  Q2 T_val:   |beta_d| < 0.3 ; beta_wd < -0.5 and beta_lr < -0.5.
  Q3 lr scaling (reference width 64): with lr ∝ 1/d and wd fixed, slope of log T_train vs log d is within +-0.3 of 0
     and slope of log T_val vs log d is > +0.5 (T_val becomes *slower* with width); with lr ∝ 1/d and wd ∝ d both slopes are within +-0.3 of 0.
  H2 is rejected if Q2's beta_d interval is outside (-0.3, 0.3) with a sign like T_train's, or if Q3's lr∝1/d,wd∝d T_val slope is > 0.3 in magnitude.
E3 (random-label capacity) is unchanged: P3 and P4 stay as written above (P4 will be assessed with the caveat that the 20k cap censors near-threshold runs).

## Amendment 2 -- 2026-11-23/24 (log of what was added after Amendment 1; no prediction above was edited)
* E4 (scope checks; `e4_scope`) was defined while E2 was running, after E1 and E3 results and before E2/E4 results were looked at. All 150 planned runs were run.
* E2 results (all 114 runs) were then analysed against Q1-Q3 as pre-specified: Q1 supported; Q2 supported for the lr/wd exponents and refuted for the width exponent (beta_d = -0.61, not within +-0.3);
  Q3 supported for T_train and refuted for T_val (see paper, Section 4.2 / Table 1 scoreboard).
* E5 (`e5_ref_replicates`, 168 runs: 8 further splits at f in {.5,.6,.7}, d in {24..256}, reference optimizer) was ADDED after seeing E1 and E2, because the T_val and rho slopes of the reference setting
  had wide intervals and E1 and E2 disagreed at f=.5. Its analysis (`analyse_e5.py`) pools E1 and E5 with the same definitions as E1 (per-split OLS slope of log10 T on log10 d over d>=24, t-interval over splits); nothing else was changed.
  The E1-only numbers are kept in the appendix tables.
* Note: the E2 grid in the first "Experiments / grid" section above (d in {16..256}, lr {3e-4,1e-3,3e-3}, wd {0.3,1,3}) was SUPERSEDED before launch by the grid of `experiments.e2_lr_wd`
  (d in {32,64,128,256}, lr {5e-4,1e-3,2e-3}, wd {0.5,1,2}, 3 splits + lr-scaled variants; reduced ranges to fit the compute budget). The E3 grid was also changed (see Amendment 3); E1 is as written.

## Amendment 3 -- 2026-11-23 (independent review found a bug in the first E3)
* The first E3 (results/superseded/e3_capacity_evalevery100.jsonl, 120 runs) used `eval_every=100`; the detector `first_cross` requires >= 3 evaluations inside a 100-step window and therefore
  could not score any fit after step 1000. 20 of the 96 runs scored "never fit" had in fact reached 99% train accuracy (final train acc >= .99). All numbers/text based on that run were discarded.
* E3 was re-run with `eval_every=50` (same configs otherwise, same seeds); `experiments.base` now asserts `eval_every <= 50`; `test_model.py` has a unit test of this limitation.
  P3 and the capacity-gate conclusions are judged on the re-run only (see paper Section 4.3). The superseded file is kept only for transparency.

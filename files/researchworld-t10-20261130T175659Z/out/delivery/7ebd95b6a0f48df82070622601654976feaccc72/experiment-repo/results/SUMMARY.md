# SUMMARY — what each result is, what it was computed on, how uncertain it is, and which claim it supports

Conventions (all result files). `coverage` is a Monte-Carlo estimate over `n_draws` independent (labeled n, unlabeled N) draws, with Wilson 95% interval `coverage_lo/hi`;
`cov_ok` = interval contains 0.95; `under_covers` = interval entirely below 0.95. A method's width is ranked against `ppipp` only if `cov_ok`. `width_ratio_vs_ppipp` = ratio of mean widths
on identical draws (<1: narrower), 95% paired-bootstrap CI over draws; `verdict` applies the ±2% equivalence margin (see `scripts/make_results.py`). `ppipp` = `ppi-python` 0.2.3 PPI++ as shipped (λ̂);
`ppipp_oracle` = oracle λ* (theory); `ppipp_pooled` = in-sample pooled linear class; `ppi` = λ=1; `classical` = labeled only. `isotonic_xfit` = cross-fitted isotonic AIPW (pre-registered primary);
`poststrat_ppi` = cross-fitted binned (post-stratified) AIPW; `oracle_m` (synthetic only) = AIPW with the true m(f) (the ceiling estimator V_eff). Simulation = superpopulation from a pool (real data) or exact generator (synthetic); the truth is the pool/generator mean.
`popinf` and `pdc` (names in the figure vocabulary) are **not run** (no runnable implementation / out of scope; reported as not run, see the end).
Claims refer to the Outline (story-repo wiki): C1 ceiling, C2 tightness/map, C3 crossover, C4 diagnostic, C5 interval construction, C6 limits.
Reproduction: see `README.md` (script → file map, seeds, runtimes).

## E1 — population ceiling of the mean (Table 1; claims C1c, C2)
**Computed on:** the whole pool of each of the 9 `ppi-python` data sets used as the population (pool sizes 1027–380091), mean estimand, 10-fold out-of-fold calibrators, seed 20261201 (`scripts/e1_screen.py`, file `headroom_screen.csv`). No simulation draws: the numbers are population quantities (label-side only), `Dhat` is a *lower bound* of D (estimation error of the calibrators), so the ceilings are lower bounds of the headroom.
**Uncertainty:** 300 bootstrap resamples of the pool rows (95% interval), columns `*_lo/_hi`; negative `Dhat` is clipped to 0 in the ratios.
**Result:** width ratio V_eff/V_PPI++ (oracle λ) at N/n=10 (1.0 = no room), isotonic calibrator, f-only; GBM(f,X) for census.

| dataset | info_set | y_type | n_pool | D/EVar | lo | hi | ceiling ratio | c_lo | c_hi | max reduction % |
|---|---|---|---|---|---|---|---|---|---|---|
| forest | f | binary | 1596 | 0.0023 | -0.0153 | 0.0227 | 0.9990 | 0.9902 | 1.0000 | 0.1028 |
| galaxies | f | binary | 16743 | -0.0047 | -0.0065 | -0.0026 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| alphafold | f | binary | 10802 | 0.0034 | -0.0037 | 0.0098 | 0.9987 | 0.9963 | 1.0000 | 0.1323 |
| gene_expression | f | score | 61150 | 0.0253 | 0.0223 | 0.0284 | 0.9948 | 0.9942 | 0.9954 | 0.5173 |
| census_income | f | score | 380091 | 0.0050 | 0.0038 | 0.0063 | 0.9979 | 0.9973 | 0.9983 | 0.2136 |
| census_income | f+X | score | 380091 | 0.0098 | 0.0080 | 0.0116 | 0.9958 | 0.9950 | 0.9966 | 0.4177 |
| census_healthcare | f | binary | 318215 | 0.0005 | 0.0003 | 0.0008 | 0.9998 | 0.9997 | 0.9999 | 0.0220 |
| census_healthcare | f+X | binary | 318215 | 0.0009 | 0.0003 | 0.0014 | 0.9996 | 0.9994 | 0.9999 | 0.0383 |
| census_education | f | score | 318215 | 0.0004 | 0.0002 | 0.0007 | 0.9998 | 0.9997 | 0.9999 | 0.0170 |
| census_education | f+X | score | 318215 | 0.0036 | 0.0027 | 0.0045 | 0.9985 | 0.9981 | 0.9988 | 0.1538 |

Largest f-only headroom over the 9 sets (isotonic, N/n=10): 0.52% of the PPI++ width (gene_expression); the 9 sets are all at most 0.52% (inside the ±2% equivalence margin). Binary-score sets (`affine(binary f)` rows) have D = 0 by construction.

## E1b — OLS-coefficient and quantile ceilings (secondary screen; claim C2, limits of the mean-only conclusion)
**Computed on:** whole pools (census_income, census_education for OLS; gene_expression, census_income, census_education for quantiles τ=.25/.5/.75), grid (n,N) ∈ {(100,100),(100,1000),(1000,1000),(1000,10000)}, 10-fold OOF calibrators, 300 bootstrap resamples of pool rows, seed 20261206 (`scripts/e1b_screen_ols_quantile.py`). Ceiling = V_eff/V_PPI++ for influence-function variances; PPI++ restricted to its linear control-variate class (one λ per coordinate / the PPI++ quantile construction). Population quantities, no coverage run yet (so *no claim of a valid shorter interval* is made from this table).

**What each bound is (for the paper's wording).** All three are the same object, V_eff/V_comparator for an influence function ψ of the estimand under i.i.d. sampling, labels missing completely at random, and the information set S available on the unlabeled rows; V_eff = E[Var(ψ|S)]/n + Var(E[ψ|S])/(n+N) is the semiparametric efficiency bound given the labeled pairs and S, the width ceiling is sqrt(V_eff/V_comparator), and the E Var term is estimated from out-of-fold residuals (upper bound), so the ceilings are lower bounds of the room.
- *Mean* (E1): ψ = Y − θ, S = f (or (f, X)); comparator = PPI++ at its oracle λ (linear control variate in f).
- *OLS coefficient j* (census_income, census_education): ψ_j = w_j(Y − X'θ), w = Γ⁻¹X; S = (f, X) with X observed on the unlabeled rows (the f+X information set; the calibrator m̂ is one of four 10-fold out-of-fold fits, listed as steps below); E[ψ_j|S] = w_j(m̂(S) − X'θ). Comparator = PPI++ with the optimal scalar κ for each coordinate (control variate w_j f), which is the `ppipp_coord` variant; the default of `ppi_ols_ci` uses one scalar λ for all coordinates and is weaker, so the ceiling against it is lower (smaller room).
- *Quantile τ* (gene_expression, census_income, census_education): ψ = 1{Y ≤ q_τ} − τ (the density factor cancels in the ratio); S = f; E[ψ|S] = F(q_τ|f) from a cross-fitted *decreasing isotonic* regression of 1{Y ≤ q_τ} on f (a monotone class: the room it measures is the room reachable by a monotone calibrator, a lower bound for an unrestricted conditional CDF). Comparator = the PPI quantile score 1{f ≤ q_τ} with its optimal κ (a PPI++-type tuning of the PPI estimating equation). ppi-python 0.2.3 ships `ppi_quantile_ci` for PPI (λ = 1) only; the PPI++ quantile interval used as reference in E8 is therefore constructed here (λ̂(θ) by test inversion), see E8.
Assumptions the ceilings do not cover: shift between labeled and unlabeled data (E7), labels chosen by the analyst, estimated-nuisance effects at finite n (that is what E8 measures).

The ceiling depends on n and N only through N/n (V_eff and V_PPI++ both scale as 1/n at fixed N/n); every ceiling below is quoted at N/n = 1 and N/n = 10 and is a width ratio (1 = no room; 0.80 = 20% shorter). N/n → ∞ gives the smallest ratio and is not what any experiment here uses.
**OLS in steps** (`step` column; ratio of the ceiling to the PPI++ per-coordinate-κ interval; 95% bootstrap CI of the pool in `headroom_screen_secondary.csv`): (i) `linear_f`: an affine calibrator of f (intercept and free slope; X only in the score) — the room a linear function of f still has over the per-coordinate κ; (ii) `1d_calibration_f`: monotone isotonic calibration of f alone, X in the score as in PPI++; (iii) `linear_fX` and `full_fX`: the calibrator also learns the X-dependence from the labels (OLS on (1,f,X); boosted trees on (f,X)). Step (i) is the PPI++ comparator with a per-coordinate scalar κ (ratio 1 by construction); how much `ppipp_coord` gains over ppi-python's default scalar λ is measured in E8.

| dataset | estimand | linear_f N/n=1 | linear_f N/n=10 | 1d_calibration_f N/n=1 | 1d_calibration_f N/n=10 | linear_fX N/n=1 | linear_fX N/n=10 | full_fX N/n=1 | full_fX N/n=10 |
|---|---|---|---|---|---|---|---|---|---|
| census_education | ols_coef0 | 0.901 | 0.811 | 0.901 | 0.811 | 0.901 | 0.811 | 0.901 | 0.809 |
| census_education | ols_coef1 | 0.891 | 0.790 | 0.891 | 0.790 | 0.891 | 0.790 | 0.890 | 0.788 |
| census_education | ols_coef2 | 0.896 | 0.800 | 0.895 | 0.799 | 0.896 | 0.800 | 0.895 | 0.799 |
| census_education | ols_coef3 | 0.890 | 0.789 | 0.890 | 0.789 | 0.890 | 0.789 | 0.889 | 0.787 |
| census_income | ols_coef0 | 0.946 | 0.894 | 0.945 | 0.893 | 0.945 | 0.893 | 0.943 | 0.889 |
| census_income | ols_coef1 | 0.950 | 0.904 | 0.950 | 0.903 | 0.950 | 0.903 | 0.948 | 0.898 |

**Quantiles** (`1d_calibration_f`: decreasing isotonic regression of 1{Y ≤ q_τ} on f):

| dataset | estimand | ceiling N/n=1 | ceiling N/n=10 | atom_flag | control_variate_constant |
|---|---|---|---|---|---|
| census_education | quantile_0.25 | 0.970 | 0.940 | True | False |
| census_education | quantile_0.5 | 0.980 | 0.960 | True | False |
| census_education | quantile_0.75 | 0.983 | 0.967 | True | False |
| census_income | quantile_0.25 | 0.933 | 0.811 | True | False |
| census_income | quantile_0.5 | 0.975 | 0.939 | False | False |
| census_income | quantile_0.75 | 0.967 | 0.927 | False | False |
| gene_expression | quantile_0.25 | 0.839 | 0.680 | False | True |
| gene_expression | quantile_0.5 | 0.898 | 0.702 | False | False |
| gene_expression | quantile_0.75 | 0.958 | 0.854 | False | False |

`control_variate_constant` = True (gene_expression quantile_0.25): the PPI control variate 1{f ≤ q_τ} takes one value on the whole pool, so PPI/PPI++ carry no information about the quantile and the PPI++ comparator *is* the classical interval; the ceiling is then the room of the monotone calibrator over classical, not over a PPI++ that learns anything. (An earlier version of this table printed 1.000 for these rows; that was a bug in the κ computation for a constant control variate, fixed and rerun.)


`atom_flag` = True: the pool quantile sits at an atom of Y (`quantile_atoms.csv`, `scripts/e8_atoms.py`: census_education has 24 distinct integer values, so all three quantiles are atoms with mass 0.15–0.21; census_income τ = .25 is the atom at 0 with mass 0.125). There the sample quantile is super-efficient, the influence function 1{Y ≤ q} − τ is not mean zero and the ceiling in this table is **not meaningful**; the quantile claim rests on gene_expression (all τ) and census_income τ = .5 and .75 (atom gap ≤ 0.0034).

## E2a — formula check V_PPI++ − V_eff = D·N/(n(n+N)) (Fig. 1a; claim C1b)
**Computed on:** exact vectorised simulation of the known-truth synthetic scenarios (22 scenarios of `scripts/synth_grid.py`, f~Beta(0.6,1.2)), (n,N) ∈ {(200,200),(200,800),(200,3200),(1000,1000),(1000,4000),(1000,16000)}, 12000 draws per cell, seed 20261202 (`scripts/e2a_formula.py`). `measured_excess` = variance of the estimator − V_eff(formula); estimators: `ppipp_oracle` (λ* from the population) and `ppipp` (`ppi-python` λ̂).
**Uncertainty:** 95% bootstrap CI of the excess variance over draws (`measured_excess_lo/_hi`); predicted values are exact (quadrature, no error).

| estimator | cells | non-degenerate cells (D/EVar>1e-6) | cells with prediction inside the 95% CI | slope measured~predicted (non-degenerate) |
|---|---|---|---|---|
| ppipp | 132 | 108 | 70 | 1.2528 |
| ppipp_oracle | 132 | 108 | 102 | 1.0065 |

Pooled slope for `ppipp_oracle`: 1.0065 (1 = formula exact). Cells beyond the CI are listed in `synthetic_formula.csv` (`covers_prediction == False`); with 95% intervals ≈5% are expected by chance. The formula is for the oracle λ: for `ppipp` (λ̂ estimated, as shipped) the measured excess is larger by the λ̂-estimation noise (slope >1; the prediction is *not* expected to be inside its CI). Supports C1b; no failure of the formula found.

## E2 — synthetic sweep: map and finite-n crossover (Fig. 1b, Fig. 2; claims C2, C3)
**Computed on:** 22 known-truth scenarios (`scripts/synth_grid.py`; f~Beta(0.6,1.2); linear and constant m = designed no-gain; sigmoid, concave, ushape, step miscalibration sweeps, binary/continuous Y, homo/heteroscedastic), n ∈ {30,50,100,200,500,1000}, N/n ∈ {1,3,10,100} (capped), ≥4000 draws per cell, paired draws across methods, seed 20261204 (`scripts/e2_synth.py`; `coverage_width.csv` rows `experiment == E2`). `D_rel` = D/E Var(Y|f) exact (quadrature).
**Uncertainty:** coverage with 95% Wilson MC interval; width ratio with 95% paired-bootstrap CI over draws (`width_ratio_lo/hi`); a cell's verdict (`narrower/equivalent/wider/inconclusive/no_coverage`) uses the ±2% equivalence margin and requires `cov_ok` of the method.

Width ratio vs `ppipp` (ppi-python as shipped), Wald, N/n = 10, isotonic (`iso`) and post-stratified (`post`) at n=100 and n=1000, ceiling = V_eff/V_PPI++ (oracle λ) width ratio, and the coverage at n=100:

| scenario | D_rel | iso n=100 | iso n=1000 | post n=100 | post n=1000 | ceiling(N/n=10) | ppipp cov n=100 | iso cov n=100 |
|---|---|---|---|---|---|---|---|---|
| linear_bin | 0.000 | 1.039 | 1.007 | 1.048 | 1.009 | 1.000 | 0.944 | 0.946 |
| linear_cont_s0.3 | 0.000 | 1.051 | 1.010 | 1.059 | 1.011 | 1.000 | 0.952 | 0.955 |
| const_bin | 0.000 | 1.037 | 1.005 | 1.029 | 1.006 | 1.000 | 0.947 | 0.951 |
| const_cont_s0.3 | 0.000 | 1.037 | 1.005 | 1.029 | 1.006 | 1.000 | 0.951 | 0.955 |
| sigmoid_bin_s0.5 | 0.002 | 1.037 | 1.006 | 1.039 | 1.007 | 0.999 | 0.939 | 0.943 |
| sigmoid_bin_s1 | 0.007 | 1.034 | 1.003 | 1.034 | 1.005 | 0.997 | 0.939 | 0.944 |
| concave_bin_s1 | 0.025 | 1.024 | 0.996 | 1.029 | 0.997 | 0.989 | 0.941 | 0.947 |
| ushape_bin_s0.5 | 0.046 | 1.021 | 0.989 | 1.024 | 0.989 | 0.980 | 0.947 | 0.950 |
| concave_cont_s0.3 | 0.049 | 1.029 | 0.989 | 1.031 | 0.989 | 0.980 | 0.937 | 0.943 |
| step_bin_s0.5 | 0.069 | 1.014 | 0.979 | 1.027 | 0.987 | 0.972 | 0.947 | 0.950 |
| ushape_cont_s0.3_a0.5 | 0.113 | 1.003 | 0.968 | 1.014 | 0.965 | 0.953 | 0.944 | 0.950 |
| step_het_a0.5 | 0.128 | 1.012 | 0.963 | 1.028 | 0.973 | 0.952 | 0.942 | 0.945 |
| sigmoid_cont_s0.1 | 0.139 | 1.003 | 0.962 | 1.073 | 0.983 | 0.951 | 0.940 | 0.951 |
| ushape_het_a0.5 | 0.150 | 1.004 | 0.961 | 1.012 | 0.954 | 0.939 | 0.947 | 0.944 |
| ushape_bin_s1 | 0.212 | 1.017 | 0.998 | 0.940 | 0.902 | 0.917 | 0.949 | 0.951 |
| step_cont_s0.3_a1 | 0.387 | 0.924 | 0.881 | 0.975 | 0.913 | 0.874 | 0.946 | 0.949 |
| step_bin_s1 | 0.387 | 0.914 | 0.880 | 0.972 | 0.912 | 0.874 | 0.943 | 0.947 |
| concave_cont_s0.1 | 0.442 | 0.934 | 0.906 | 1.033 | 0.920 | 0.898 | 0.944 | 0.953 |
| ushape_cont_s0.3_a1 | 0.451 | 1.009 | 0.993 | 0.877 | 0.822 | 0.849 | 0.945 | 0.948 |
| ushape_cont_s0.1_a0.5 | 1.016 | 0.830 | 0.801 | 0.946 | 0.787 | 0.745 | 0.941 | 0.950 |
| step_cont_s0.1_a1 | 3.479 | 0.687 | 0.645 | 0.887 | 0.748 | 0.639 | 0.939 | 0.947 |
| ushape_cont_s0.1_a1 | 4.063 | 0.992 | 0.981 | 0.653 | 0.518 | 0.539 | 0.946 | 0.946 |

Verdict counts over all E2 cells (Wald):

| method | equivalent | inconclusive | narrower | no_coverage | wider |
|---|---|---|---|---|---|
| isotonic_xfit | 136 | 4 | 65 | 70 | 77 |
| poststrat_ppi | 99 | 1 | 85 | 70 | 97 |

Crossover (smallest n from which the method is `narrower` than `ppipp` at every larger n of the grid, among the scenarios where it exists):

| method | N_over_n | scenarios_with_nstar | min_D_rel | n_star_median | n_star_min | n_star_max |
|---|---|---|---|---|---|---|
| isotonic_xfit | 1 | 6 | 0.150 | 100.000 | 30.000 | 1000.000 |
| isotonic_xfit | 10 | 10 | 0.069 | 300.000 | 30.000 | 1000.000 |
| isotonic_xfit | 100 | 3 | 0.387 | 100.000 | 50.000 | 100.000 |
| poststrat_ppi | 1 | 8 | 0.150 | 150.000 | 50.000 | 500.000 |
| poststrat_ppi | 10 | 10 | 0.113 | 100.000 | 50.000 | 1000.000 |
| poststrat_ppi | 100 | 7 | 0.212 | 100.000 | 30.000 | 200.000 |

Reading: gains over `ppipp` appear only when D/E Var(Y|f) is above ~0.1 and n is above ~100–200; below that the calibrated estimator is *wider* than `ppipp` (by up to 10% at n=30) because of the estimation noise in the cross-fitted calibrator. Supports C2's map and C3; no-gain scenarios (linear, constant) show no `narrower` cell.

## E3 — real-data coverage and width (Table 2, Fig. 2; claims C2, C3, C5)
**Computed on:** superpopulation simulation from each pool (resampling pool rows without replacement; labeled n, unlabeled N; the truth is the pool mean): n ∈ {30,50,100,300,1000}, N/n ∈ {1,3,10,100}, cells capped at 0.1·pool (0.2·pool if pool < 2000); information set f for all 9 sets (R = 4000 draws per cell), f+X (cross-fitted boosted trees) for the census sets (R = 1000); seed base 20261203 (`scripts/e3_real.py`, design in `scripts/grid.py`). All methods are evaluated on identical draws.
**Uncertainty:** coverage with 95% Wilson MC interval (`cov_ok` = interval contains 0.95; `under_covers` = whole interval below 0.95); width ratio vs `ppipp` with paired-bootstrap 95% CI; verdicts with the ±2% margin; widths are ranked only among `cov_ok` cells. Important: with 4000 draws a true coverage of 0.945 is `cov_ok`; with 1000 draws (f+X) the MC half-width is ≈1.4 points.

Aggregates over the `f`-only cells (counting rule: a cell is one (dataset, n, N) combination with Wald intervals, R = 4000; `cov_ok` and `under_covers` as defined above): Finite-population rule: 20 of the 122 f-only cells have (n+N)/M > 0.05 and are `finite_pop_demo` (not ranked; the Wald SE has no finite-population correction, so the coverage of these cells is biased upward, not a property of the method: `ppipp` coverage 0.902–0.963, SE/SD of the estimator 0.934–1.078); the counts below are over the other 102 cells. `ppipp`: 24 of 102 cells `cov_ok`, 78 `under_covers`; at n ≥ 300: 21 of 28 `cov_ok`, 7 `under_covers`. `isotonic_xfit`: 102 cells, 44 `cov_ok` (21 where `ppipp` also covers); verdicts: narrower 0, equivalent 24, inconclusive 2, wider 18, no_coverage 58; width ratio vs `ppipp` over its `cov_ok` cells 1.001–1.102; over the cells where both cover 1.001–1.027. `poststrat_ppi`: 102 cells, 39 `cov_ok` (21 where `ppipp` also covers); verdicts: narrower 0, equivalent 14, inconclusive 1, wider 24, no_coverage 63; width ratio vs `ppipp` over its `cov_ok` cells 1.002–1.827; over the cells where both cover 1.002–1.195.

Per data set and information set (Wald intervals; counts of cells by verdict of the method against `ppipp`; ratio range over the method's cov_ok cells):

| dataset | info | method | cells | ppipp_cov_min | ppipp_cov_ok | narrower | equiv | wider | inconcl | no_cov | ratio_covok_min | ratio_covok_max | matched_ratio_median | matched_ratio_n300plus |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alphafold | f | iso | 7 | 0.878 | 0 | 0 | 0 | 2 | 0 | 5 | 1.023 | 1.033 | 0.977 |  |
| alphafold | f | post | 7 | 0.878 | 0 | 0 | 0 | 2 | 0 | 5 | 1.090 | 1.167 | 1.140 |  |
| census_education | f | iso | 18 | 0.898 | 5 | 0 | 3 | 3 | 0 | 12 | 1.005 | 1.042 | 1.018 | 1.014 |
| census_education | f | post | 18 | 0.898 | 5 | 0 | 3 | 5 | 0 | 10 | 1.006 | 1.083 | 1.047 | 1.013 |
| census_education | f+X | iso | 18 | 0.902 | 7 | 0 | 4 | 7 | 1 | 6 | 1.005 | 1.087 | 1.012 | 1.001 |
| census_education | f+X | gbm | 18 | 0.902 | 7 | 0 | 0 | 11 | 0 | 7 | 1.029 | 1.167 | 1.075 | 1.089 |
| census_healthcare | f | iso | 18 | 0.925 | 7 | 0 | 7 | 4 | 0 | 7 | 1.003 | 1.071 | 1.018 | 1.006 |
| census_healthcare | f | post | 18 | 0.925 | 7 | 0 | 5 | 6 | 0 | 7 | 1.004 | 1.171 | 1.034 | 1.009 |
| census_healthcare | f+X | iso | 18 | 0.913 | 7 | 0 | 6 | 5 | 0 | 7 | 1.003 | 1.077 | 1.014 | 1.011 |
| census_healthcare | f+X | gbm | 18 | 0.913 | 7 | 0 | 0 | 13 | 0 | 5 | 1.024 | 1.227 | 1.092 | 1.056 |
| census_income | f | iso | 18 | 0.801 | 2 | 0 | 2 | 0 | 0 | 16 | 1.009 | 1.014 | 1.000 | 1.005 |
| census_income | f | post | 18 | 0.801 | 2 | 0 | 1 | 0 | 1 | 16 | 1.012 | 1.020 | 1.024 | 1.010 |
| census_income | f+X | iso | 18 | 0.809 | 3 | 0 | 3 | 0 | 0 | 15 | 1.008 | 1.014 | 1.009 | 1.016 |
| census_income | f+X | gbm | 18 | 0.809 | 3 | 0 | 0 | 3 | 0 | 15 | 1.027 | 1.056 | 1.036 | 1.039 |
| forest | f | iso | 1 | 0.897 | 0 | 0 | 0 | 0 | 0 | 1 |  |  | 0.834 |  |
| forest | f | post | 1 | 0.897 | 0 | 0 | 0 | 0 | 0 | 1 |  |  | 1.052 |  |
| galaxies | f | iso | 9 | 0.914 | 1 | 0 | 1 | 2 | 1 | 5 | 1.008 | 1.052 | 0.996 | 0.988 |
| galaxies | f | post | 9 | 0.914 | 1 | 0 | 1 | 2 | 0 | 6 | 1.010 | 1.112 | 1.076 | 0.999 |
| gene_expression | f | iso | 13 | 0.927 | 5 | 0 | 5 | 3 | 1 | 4 | 1.001 | 1.033 | 0.983 | 0.994 |
| gene_expression | f | post | 13 | 0.927 | 5 | 0 | 2 | 7 | 0 | 4 | 1.005 | 1.600 | 1.094 | 0.996 |
| plankton | f | iso | 18 | 0.866 | 4 | 0 | 6 | 4 | 0 | 8 | 1.001 | 1.102 | 0.894 | 0.981 |
| plankton | f | post | 18 | 0.866 | 4 | 0 | 2 | 2 | 0 | 14 | 1.002 | 1.827 | 1.275 | 1.000 |

Reading: no real f-only cell has a `narrower` verdict for isotonic or post-stratified PPI (cov_ok) at the pre-set margin; most cov_ok cells are `equivalent` or `wider`. Wald intervals under-cover at small n on skewed or rare-event outcomes for *every* method including `ppipp` itself (e.g. census_income n=30: 0.80–0.84, alphafold n=30: 0.88–0.89; the SE under-estimates the SD of the estimator by 10–20%), so most small-n cells are `no_coverage` and their widths are not ranked; `matched_ratio_*` is the coverage-fair secondary view (ratio of the oracle-level widths `width_matched95`, an empirical 95% quantile from the same draws, so it carries a few % of MC noise and no CI; a diagnostic, not a procedure). The few `narrower` cells of `ppi` (λ=1) and `ppipp_oracle` are listed in `coverage_width.csv`. See `coverage_width.csv` for every cell; under-coverage of `ppipp` itself at small n (`ppipp cov_ok %`) is part of the result: widths of such cells are not ranked.


**E3, information set f+X (R = 1000 draws per cell, census pools).** Status: complete (3 of 3 census pools).
Over 54 ranked f+X cells (3 further cells are `finite_pop_demo`), `ppipp` is `cov_ok` in 17 (MC half-width ≈ 1.4 points at R = 1000, so `cov_ok` here is a weaker statement than at R = 4000).
`isotonic_xfit` (isotonic on f (X only in the score)): verdicts vs `ppipp` narrower 0, equivalent 13, inconclusive 1, wider 12, no_coverage 28; paired ratio over its `cov_ok` cells 1.003–1.087; at n ≥ 300: 1.003–1.026.
`gbm_fx_xfit` (boosted trees on (f, X)): verdicts vs `ppipp` narrower 0, equivalent 0, inconclusive 0, wider 27, no_coverage 27; paired ratio over its `cov_ok` cells 1.024–1.227; at n ≥ 300: 1.024–1.131.
Reading: no f+X cell has a `narrower` verdict for either calibrator; learning the X-dependence of m from n ≤ 1000 labels (boosted trees) costs width relative to PPI++ rather than saving it, and the isotonic calibrator on f is `equivalent` or `wider` than PPI++ in its covering cells. This is the mean; the OLS and quantile estimands are in E1b and E8.

## E4 — interval-construction axis (Fig. 3; claim C5)
**Computed on:** binary Y (all six sets are binary): ballots, forest, galaxies, linear_bin, sigmoid_bin_s1, ushape_bin_s0.5; n ∈ {30,50,100,300}, N/n ∈ {1,10}, 4000 draws per cell, seed 20261205 (`scripts/e4_construct.py`). Constructions: Wald, Wald clipped to [0,1] (`wald_clip`; the fair comparator for the bounded constructions), Student-t (n−1 df), bootstrap-t (clipped to [0,1]), Wilson-type score interval (constructed here; it evaluates Var(Y) as θ(1−θ), exact for binary Y only, which is why E4 uses binary outcomes; it falls back to Wald when the quadratic has no real root and is clipped to [0,1]).
**Uncertainty:** as in E3; `width_ratio_vs_wald_same_method` is the paired width ratio against the Wald interval of the same point estimator (CI columns in `construction.csv`). Rank widths only among `cov_ok` cells. The table excludes the 6 real-pool cells with (n+N)/M > 0.05 (`fp_demo` in `construction.csv`: finite-population demonstrations, Wald SEs without FPC over-cover there).

| method | interval | cells | mean_coverage | min_coverage | cov_ok_pct | under_covers_pct | width_ratio_vs_wald_median | width_ratio_vs_wald_min | width_ratio_vs_wald_max |
|---|---|---|---|---|---|---|---|---|---|
| isotonic_xfit | boot_t | 31 | 0.954 | 0.924 | 48.387 | 16.129 | 1.013 | 0.989 | 1.271 |
| isotonic_xfit | t | 31 | 0.949 | 0.930 | 87.097 | 12.903 | 1.025 | 1.004 | 1.044 |
| isotonic_xfit | wald | 31 | 0.944 | 0.923 | 58.065 | 41.935 | 1.000 | 1.000 | 1.000 |
| isotonic_xfit | wald_clip | 31 | 0.944 | 0.923 | 58.065 | 41.935 | 1.000 | 0.979 | 1.000 |
| isotonic_xfit | wilson | 31 | 0.950 | 0.925 | 87.097 | 6.452 | 0.971 | 0.930 | 0.995 |
| ppipp | boot_t | 31 | 0.951 | 0.929 | 58.065 | 16.129 | 1.017 | 0.988 | 1.524 |
| ppipp | t | 31 | 0.943 | 0.913 | 74.194 | 25.806 | 1.025 | 1.004 | 1.044 |
| ppipp | wald | 31 | 0.938 | 0.904 | 38.710 | 61.290 | 1.000 | 1.000 | 1.000 |
| ppipp | wald_clip | 31 | 0.938 | 0.904 | 38.710 | 61.290 | 1.000 | 0.983 | 1.000 |
| ppipp | wilson | 31 | 0.947 | 0.927 | 80.645 | 19.355 | 0.963 | 0.928 | 0.993 |

## E5 — label-only diagnostic D̂_n (Fig. 4; claim C4)
**Computed on:** the same draws as E3 (real, f-only) and E2 (synthetic), cells with n ≥ 50. `predicted_ratio_mean` = mean over draws of sqrt(V_eff-hat/V_PPI++-hat) from the n labeled points only (cross-fitted isotonic, bias-corrected D̂_n clipped at 0, `pwci/diagnostic.py`); `measured_ratio` = paired width ratio `isotonic_xfit`/`ppipp` on those draws (CI `measured_ratio_lo/hi`, which is *not* restricted to covering cells). 'gain' := predicted < 0.98, resp. upper CI of measured ratio < 0.98.
**Uncertainty:** `predicted_ratio_q025/q975` across draws; `predicted_ratio_ciD_lo/hi` from the CI of D̂_n; measured-ratio paired bootstrap CI.

| experiment | cells | spearman_predicted_vs_measured | predicted_gain | measured_gain | both_gain | predicted_gain_but_measured_not | measured_gain_but_not_predicted | median_predicted_ratio | frac_draws_Dhat_ci_excludes0 |
|---|---|---|---|---|---|---|---|---|---|
| E2 | 286 | 0.576 | 96 | 69 | 69 | 27 | 0 | 0.992 | 0.269 |
| E3 | 92 |  | 1 | 0 | 0 | 1 | 0 | 0.999 | 0.028 |

Reading: on real f-only data D̂_n is not significantly above 0 in almost all draws, the predicted ratio is ≈1 and the measured ratio is ≥1 or equivalent: the diagnostic says 'no gain' in all but one of the 92 real cells (alphafold n=50, N=500: predicted mean ratio 0.974, measured 1.077 — a false alarm; AlphaFold has a near-binary predictor and few labels). On the synthetic sweep it tracks D (see the Spearman column). Where the measured ratio is >1 at small n (calibrator noise) the diagnostic cannot predict it (it models the asymptotic ratio ≤ 1); these cells are the 'misleads' of C4. The rank correlation is reported as NaN where the predicted ratios span less than 0.1 (all real cells: 0.974–1.000), because it would then measure noise.

## E6 — ablation ladder: where any gain comes from (claim C6iii; Fig. 3 supporting)
**Status: complete** (all 9 planned sources).
**Computed on:** f-only: four real pools (gene_expression, census_income, forest, galaxies) and four synthetic scenarios (linear_bin, sigmoid_bin_s1, step_bin_s0.5, ushape_cont_s0.3_a1); f+X: census_income; n ∈ {100, 1000}, N/n ∈ {1, 10} (capped at 0.1·pool, 0.2·pool if pool < 2000), 2000 draws per cell, identical draws for all rungs, seed base 20261208 (`scripts/e6_ablation.py`). Rungs: `oracle-lam` = PPI++ with the population λ* (removes λ-noise), `lin-xf` = cross-fitted affine calibrator, `iso-xf`/`bin-xf`/`spl-xf`/`gbm-xf`/`auto-xf` = cross-fitted isotonic/binned/spline/boosted-tree on f/inner-CV choice, `*-in` = the same calibrator fitted and evaluated on the same rows (no cross-fitting), `gbmFX-*` boosted trees on (f, X).
**Uncertainty:** 2000 draws: Wilson MC half-width ≈ 1.0 point at 0.95; the ratio is the paired ratio of mean widths vs `ppipp` (CI columns `width_ratio_lo/hi` and `verdict` with the ±2% margin in `ablation.csv`). Because R = 2000, coverage differences of less than about 2 points between rungs are not resolved; the rungs are compared by width ratio and the `*-in` rungs by coverage loss, which is large.

Width ratio vs `ppipp` per cell (< 1 narrower):

| dataset | info | n | N | oracle-lam | lin-xf | iso-xf | bin-xf | spl-xf | auto-xf | gbm-xf | gbmFX-xf | iso-in | spl-in | bin-in | gbmFX-in |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| census_income | f | 100 | 100 | 1.010 | 1.021 | 1.043 | 1.045 | 1.042 | 1.031 | 1.047 |  | 0.951 | 0.977 | 1.020 |  |
| census_income | f | 100 | 1000 | 0.994 | 1.020 | 1.076 | 1.078 | 1.072 | 1.047 | 1.084 |  | 0.862 | 0.923 | 1.020 |  |
| census_income | f | 1000 | 1000 | 1.001 | 1.002 | 1.009 | 1.012 | 1.005 | 1.004 | 1.018 |  | 0.986 | 0.997 | 1.008 |  |
| census_income | f | 1000 | 10000 | 0.991 | 0.993 | 1.009 | 1.017 | 0.998 | 0.997 | 1.033 |  | 0.955 | 0.981 | 1.007 |  |
| census_income | f+X | 100 | 100 | 1.010 | 1.020 | 1.043 |  |  |  |  | 1.062 |  |  |  | 0.883 |
| census_income | f+X | 100 | 1000 | 0.994 | 1.020 | 1.074 |  |  |  |  | 1.124 |  |  |  | 0.701 |
| census_income | f+X | 1000 | 1000 | 1.001 | 1.002 | 1.009 |  |  |  |  | 1.027 |  |  |  | 0.930 |
| census_income | f+X | 1000 | 10000 | 0.991 | 0.993 | 1.009 |  |  |  |  | 1.057 |  |  |  | 0.827 |
| forest | f | 100 | 100 | 1.006 | 1.015 | 1.025 | 1.052 | 1.028 | 1.020 | 1.057 |  | 0.975 | 0.991 | 1.025 |  |
| galaxies | f | 100 | 100 | 1.003 | 1.008 | 1.019 | 1.034 | 1.018 | 1.013 | 1.037 |  | 0.974 | 0.993 | 1.010 |  |
| galaxies | f | 100 | 1000 | 0.999 | 1.012 | 1.044 | 1.088 | 1.044 | 1.029 | 1.096 |  | 0.918 | 0.971 | 1.018 |  |
| gene_expression | f | 100 | 100 | 1.002 | 1.004 | 1.007 | 1.035 | 1.005 | 1.004 | 1.013 |  | 0.991 | 0.999 | 1.022 |  |
| gene_expression | f | 100 | 1000 | 0.987 | 0.994 | 1.021 | 1.197 | 1.003 | 0.998 | 1.055 |  | 0.916 | 0.969 | 1.105 |  |
| gene_expression | f | 1000 | 1000 | 1.000 | 1.000 | 1.001 | 1.005 | 1.000 | 1.000 | 1.002 |  | 0.996 | 0.999 | 1.005 |  |
| linear_bin | f | 100 | 100 | 1.002 | 1.008 | 1.018 | 1.021 | 1.017 | 1.013 | 1.041 |  | 0.974 | 0.992 | 1.000 |  |
| linear_bin | f | 100 | 1000 | 1.002 | 1.016 | 1.040 | 1.048 | 1.039 | 1.029 | 1.097 |  | 0.938 | 0.980 | 0.997 |  |
| linear_bin | f | 1000 | 1000 | 1.000 | 1.001 | 1.003 | 1.004 | 1.002 | 1.001 | 1.016 |  | 0.993 | 0.999 | 1.000 |  |
| linear_bin | f | 1000 | 10000 | 1.000 | 1.001 | 1.007 | 1.009 | 1.004 | 1.002 | 1.040 |  | 0.985 | 0.998 | 1.000 |  |
| sigmoid_bin_s1 | f | 100 | 100 | 1.003 | 1.010 | 1.017 | 1.016 | 1.022 | 1.014 | 1.046 |  | 0.978 | 0.987 | 0.993 |  |
| sigmoid_bin_s1 | f | 100 | 1000 | 1.004 | 1.020 | 1.034 | 1.034 | 1.044 | 1.030 | 1.096 |  | 0.956 | 0.974 | 0.987 |  |
| sigmoid_bin_s1 | f | 1000 | 1000 | 1.000 | 1.001 | 1.001 | 1.002 | 1.001 | 1.001 | 1.016 |  | 0.993 | 0.997 | 0.997 |  |
| sigmoid_bin_s1 | f | 1000 | 10000 | 1.000 | 1.002 | 1.003 | 1.005 | 1.002 | 1.003 | 1.035 |  | 0.987 | 0.995 | 0.995 |  |
| step_bin_s0.5 | f | 100 | 100 | 1.002 | 1.008 | 1.006 | 1.011 | 1.009 | 1.008 | 1.026 |  | 0.966 | 0.985 | 0.996 |  |
| step_bin_s0.5 | f | 100 | 1000 | 1.001 | 1.015 | 1.013 | 1.028 | 1.022 | 1.020 | 1.063 |  | 0.916 | 0.961 | 0.988 |  |
| step_bin_s0.5 | f | 1000 | 1000 | 1.000 | 1.001 | 0.991 | 0.994 | 0.994 | 0.991 | 1.002 |  | 0.983 | 0.992 | 0.990 |  |
| step_bin_s0.5 | f | 1000 | 10000 | 1.000 | 1.002 | 0.979 | 0.987 | 0.986 | 0.980 | 1.009 |  | 0.960 | 0.981 | 0.978 |  |
| ushape_cont_s0.3_a1 | f | 100 | 100 | 0.973 | 0.981 | 1.004 | 0.932 | 0.915 | 0.927 | 0.936 |  | 0.989 | 0.888 | 0.908 |  |
| ushape_cont_s0.3_a1 | f | 100 | 1000 | 0.950 | 0.967 | 1.009 | 0.878 | 0.841 | 0.871 | 0.887 |  | 0.980 | 0.785 | 0.827 |  |
| ushape_cont_s0.3_a1 | f | 1000 | 1000 | 0.973 | 0.974 | 0.996 | 0.906 | 0.900 | 0.906 | 0.911 |  | 0.993 | 0.898 | 0.902 |  |
| ushape_cont_s0.3_a1 | f | 1000 | 10000 | 0.950 | 0.952 | 0.993 | 0.822 | 0.810 | 0.822 | 0.835 |  | 0.988 | 0.805 | 0.814 |  |

Coverage per cell:

| dataset | info | n | N | ppipp | oracle-lam | lin-xf | iso-xf | bin-xf | spl-xf | auto-xf | gbm-xf | gbmFX-xf | iso-in | spl-in | bin-in | gbmFX-in |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| census_income | f | 100 | 100 | 0.889 | 0.903 | 0.893 | 0.896 | 0.895 | 0.898 | 0.896 | 0.894 |  | 0.878 | 0.882 | 0.890 |  |
| census_income | f | 100 | 1000 | 0.886 | 0.899 | 0.896 | 0.891 | 0.899 | 0.894 | 0.889 | 0.895 |  | 0.836 | 0.855 | 0.883 |  |
| census_income | f | 1000 | 1000 | 0.943 | 0.945 | 0.945 | 0.943 | 0.945 | 0.942 | 0.944 | 0.944 |  | 0.940 | 0.941 | 0.943 |  |
| census_income | f | 1000 | 10000 | 0.939 | 0.945 | 0.946 | 0.941 | 0.944 | 0.942 | 0.942 | 0.939 |  | 0.929 | 0.938 | 0.939 |  |
| census_income | f+X | 100 | 100 | 0.897 | 0.912 | 0.908 | 0.909 |  |  |  |  | 0.907 |  |  |  | 0.860 |
| census_income | f+X | 100 | 1000 | 0.879 | 0.906 | 0.892 | 0.888 |  |  |  |  | 0.892 |  |  |  | 0.741 |
| census_income | f+X | 1000 | 1000 | 0.952 | 0.953 | 0.953 | 0.952 |  |  |  |  | 0.952 |  |  |  | 0.932 |
| census_income | f+X | 1000 | 10000 | 0.944 | 0.942 | 0.943 | 0.942 |  |  |  |  | 0.942 |  |  |  | 0.876 |
| forest | f | 100 | 100 | 0.943 | 0.952 | 0.952 | 0.955 | 0.949 | 0.945 | 0.950 | 0.951 |  | 0.944 | 0.940 | 0.949 |  |
| galaxies | f | 100 | 100 | 0.940 | 0.945 | 0.944 | 0.947 | 0.949 | 0.945 | 0.948 | 0.942 |  | 0.934 | 0.942 | 0.939 |  |
| galaxies | f | 100 | 1000 | 0.937 | 0.944 | 0.940 | 0.936 | 0.940 | 0.941 | 0.946 | 0.937 |  | 0.905 | 0.920 | 0.932 |  |
| gene_expression | f | 100 | 100 | 0.946 | 0.949 | 0.949 | 0.951 | 0.952 | 0.948 | 0.951 | 0.952 |  | 0.947 | 0.947 | 0.953 |  |
| gene_expression | f | 100 | 1000 | 0.955 | 0.957 | 0.958 | 0.960 | 0.957 | 0.964 | 0.961 | 0.959 |  | 0.936 | 0.955 | 0.953 |  |
| gene_expression | f | 1000 | 1000 | 0.956 | 0.957 | 0.956 | 0.956 | 0.954 | 0.956 | 0.957 | 0.958 |  | 0.955 | 0.956 | 0.956 |  |
| linear_bin | f | 100 | 100 | 0.936 | 0.938 | 0.938 | 0.938 | 0.938 | 0.936 | 0.939 | 0.938 |  | 0.926 | 0.929 | 0.930 |  |
| linear_bin | f | 100 | 1000 | 0.949 | 0.951 | 0.954 | 0.951 | 0.950 | 0.950 | 0.950 | 0.944 |  | 0.921 | 0.935 | 0.944 |  |
| linear_bin | f | 1000 | 1000 | 0.955 | 0.954 | 0.954 | 0.951 | 0.956 | 0.954 | 0.956 | 0.956 |  | 0.952 | 0.953 | 0.953 |  |
| linear_bin | f | 1000 | 10000 | 0.950 | 0.950 | 0.952 | 0.953 | 0.951 | 0.951 | 0.953 | 0.950 |  | 0.945 | 0.947 | 0.950 |  |
| sigmoid_bin_s1 | f | 100 | 100 | 0.954 | 0.955 | 0.955 | 0.957 | 0.956 | 0.958 | 0.957 | 0.957 |  | 0.948 | 0.951 | 0.952 |  |
| sigmoid_bin_s1 | f | 100 | 1000 | 0.948 | 0.947 | 0.953 | 0.946 | 0.948 | 0.948 | 0.948 | 0.941 |  | 0.928 | 0.934 | 0.938 |  |
| sigmoid_bin_s1 | f | 1000 | 1000 | 0.947 | 0.949 | 0.947 | 0.946 | 0.948 | 0.948 | 0.948 | 0.949 |  | 0.945 | 0.949 | 0.948 |  |
| sigmoid_bin_s1 | f | 1000 | 10000 | 0.952 | 0.951 | 0.953 | 0.952 | 0.953 | 0.951 | 0.952 | 0.961 |  | 0.949 | 0.950 | 0.951 |  |
| step_bin_s0.5 | f | 100 | 100 | 0.937 | 0.941 | 0.941 | 0.942 | 0.940 | 0.944 | 0.942 | 0.939 |  | 0.928 | 0.938 | 0.935 |  |
| step_bin_s0.5 | f | 100 | 1000 | 0.960 | 0.961 | 0.960 | 0.958 | 0.959 | 0.964 | 0.959 | 0.954 |  | 0.939 | 0.951 | 0.955 |  |
| step_bin_s0.5 | f | 1000 | 1000 | 0.941 | 0.943 | 0.941 | 0.939 | 0.935 | 0.941 | 0.938 | 0.941 |  | 0.936 | 0.940 | 0.938 |  |
| step_bin_s0.5 | f | 1000 | 10000 | 0.945 | 0.945 | 0.946 | 0.945 | 0.946 | 0.946 | 0.943 | 0.943 |  | 0.940 | 0.943 | 0.942 |  |
| ushape_cont_s0.3_a1 | f | 100 | 100 | 0.950 | 0.954 | 0.955 | 0.947 | 0.955 | 0.950 | 0.956 | 0.952 |  | 0.945 | 0.946 | 0.949 |  |
| ushape_cont_s0.3_a1 | f | 100 | 1000 | 0.949 | 0.951 | 0.952 | 0.950 | 0.952 | 0.946 | 0.946 | 0.949 |  | 0.943 | 0.928 | 0.941 |  |
| ushape_cont_s0.3_a1 | f | 1000 | 1000 | 0.950 | 0.949 | 0.951 | 0.949 | 0.950 | 0.951 | 0.950 | 0.956 |  | 0.948 | 0.952 | 0.950 |  |
| ushape_cont_s0.3_a1 | f | 1000 | 10000 | 0.954 | 0.950 | 0.949 | 0.952 | 0.946 | 0.944 | 0.947 | 0.944 |  | 0.949 | 0.942 | 0.943 |  |

Verdict counts per rung over all E6 cells (vs `ppipp`, Wald; `no_coverage` = the rung's own coverage interval excludes 0.95 and its width is not ranked):

| method | narrower | equivalent | inconclusive | wider | no_coverage | finite_pop_demo |
|---|---|---|---|---|---|---|
| auto_xfit | 4 | 11 | 2 | 2 | 5 | 2 |
| binned_insample | 5 | 9 | 0 | 2 | 8 | 2 |
| binned_xfit | 4 | 9 | 0 | 6 | 5 | 2 |
| gbm_f_xfit | 4 | 7 | 0 | 7 | 6 | 2 |
| gbm_fx_insample | 0 | 0 | 0 | 0 | 4 | 0 |
| gbm_fx_xfit | 0 | 0 | 0 | 2 | 2 | 0 |
| isotonic_insample | 1 | 9 | 1 | 0 | 13 | 2 |
| isotonic_xfit | 1 | 18 | 1 | 2 | 6 | 2 |
| linear_insample | 4 | 18 | 0 | 0 | 6 | 2 |
| linear_xfit | 3 | 18 | 1 | 0 | 6 | 2 |
| ppipp_oracle | 4 | 18 | 0 | 0 | 6 | 2 |
| spline_insample | 5 | 10 | 0 | 0 | 9 | 2 |
| spline_xfit | 4 | 12 | 0 | 3 | 5 | 2 |

**Reading.**
(1) Real pools: 0 of 60 (cell, cross-fitted rung) comparisons with `f` as the only predictor, on gene_expression, census_income, forest and galaxies, are `narrower` (the rung covers and its paired-ratio CI is below 1 − 2%). No cross-fitted calibrator of `f`, from affine to boosted trees, gives a ranked gain over `ppipp` there: at n = 1000 the ratios of the 18 f-only rungs are 0.993–1.033 (0.993–1.018 over the 17 that cover; 1 rung does not cover), within what the E1 ceiling allows; with the covariates in the score (f+X, census_income, item (5)) the 6 rungs at n = 1000 (6 cover) have ratios 0.993–1.057; over all 24 real-pool rungs at n = 1000 the range is 0.993–1.057, none narrower; at n = 100 the calibrator's estimation noise makes the flexible rungs wider (up to 1.197); λ-noise alone is worth little (`oracle-lam` 0.987–1.010).
(2) Synthetic scenarios with a monotone m(f): linear_bin, sigmoid_bin_s1: no rung is `narrower`. step_bin_s0.5 (monotone, discontinuous m): isotonic cross-fitting is `narrower` in 1 cell (ratio 0.979; n=1000, N=10000) and not elsewhere.
(3) ushape_cont_s0.3_a1 (a non-monotone m(f), which a scalar λ cannot represent): the spline, binned, boosted-tree and `auto` calibrators are `narrower` in all 4 cells, ratios 0.810–0.936 (spline 0.810–0.915), with valid coverage; isotonic cross-fitting does not gain (it is monotone). A designed scenario, not a real pool: the gain exists when the ceiling is large and the calibrator class contains the shape.
(4) Cross-fitting is what keeps coverage: the in-sample rungs reach ratios as low as 0.701 but are `under_covers` in 45 of 112 cells (minimum coverage 0.741); their narrowness is not a result.
(5) f+X (census_income, boosted trees on (f, X)): 0 of 4 cross-fitted cells are `narrower`; ratios 1.027–1.124, so learning the X-dependence of m from n ≤ 1000 labels costs width.

## E7 — label→unlabeled shift (plankton; claim C6i)
**Computed on:** plankton pool, labeled points from the 2013 pool, unlabeled features from 2014, target = measured 2014 mean of Y; n ∈ {100,300,1000,3000,10000}, N ∈ {1000,30000}, 4000 draws, seed 20261207 (`scripts/e7_plankton.py`). `ppipp_pooled`, `poststrat_ppi`, `isotonic_xfit`: pooled forms; `isotonic_unpooled_xfit`: unpooled. Coverage vs the 2014 truth (Wald):

| method | N=1000 n=100 | N=1000 n=300 | N=1000 n=1000 | N=1000 n=3000 | N=1000 n=10000 | N=30000 n=100 | N=30000 n=300 | N=30000 n=1000 | N=30000 n=3000 | N=30000 n=10000 |
|---|---|---|---|---|---|---|---|---|---|---|
| classical | 0.530 | 0.074 | 0.000 | 0.000 | 0.000 | 0.521 | 0.062 | 0.000 | 0.000 | 0.000 |
| isotonic_unpooled_xfit | 0.969 | 0.942 | 0.873 | 0.820 | 0.796 | 0.962 | 0.934 | 0.738 | 0.334 | 0.018 |
| isotonic_xfit | 0.946 | 0.660 | 0.004 | 0.000 | 0.000 | 0.962 | 0.926 | 0.623 | 0.018 | 0.000 |
| poststrat_ppi | 0.623 | 0.598 | 0.003 | 0.000 | 0.000 | 0.620 | 0.858 | 0.616 | 0.016 | 0.000 |
| ppi | 0.952 | 0.949 | 0.948 | 0.939 | 0.936 | 0.942 | 0.946 | 0.945 | 0.930 | 0.918 |
| ppipp | 0.952 | 0.938 | 0.053 | 0.000 | 0.000 | 0.942 | 0.946 | 0.945 | 0.930 | 0.823 |
| ppipp_pooled | 0.941 | 0.655 | 0.004 | 0.000 | 0.000 | 0.959 | 0.923 | 0.624 | 0.017 | 0.000 |

**Uncertainty:** 95% Wilson MC intervals (`coverage_lo/hi`), bias in units of the SE (`bias_relative_to_se`) in `shift.csv`.
Reading: coverage collapses with n for every method that moves toward the labeled population (the pooled/λ̂ forms target a mixture of the two populations); only λ=1 `ppi` (which is valid for any shift of f-distribution that keeps the rectifier unbiased) remains near nominal. The rate is the measured bias/SE growth with n.

## E8 — OLS coefficients and quantiles: coverage and width (claim C2b: conditional on the estimand; secondary to the mean)
**Status: complete** (all 5 planned dataset × estimand runs).
**Computed on:** census_income and census_education OLS coefficients (truth = pool OLS coefficient) and gene_expression, census_income, census_education quantiles τ ∈ {.25,.5,.75} (information set f, truth = pool quantile); n ∈ {100,300,1000}, N/n ∈ {1,10} (capped at 0.1·pool), plus census_income OLS at n = 3000, N/n ∈ {1,3} where delivered (an extension to test n > 1000; 3 of 91 (dataset, estimand, n, N) cells have (n+N)/M > 0.05 and are `finite_pop_demo`: not ranked, coverage biased upward), 95% intervals, identical draws for all methods, seed base 20261209 (`scripts/e8_ols_quantile.py`; file `coverage_secondary.csv`, same columns as `coverage_width.csv` plus those listed in `results/README.md`). Draws per cell: census_income ols: 4000 draws, census_education ols: 4000 draws, gene_expression quantile: 4000 draws, census_income quantile: 4000 draws, census_education quantile: 4000 draws (the design was fixed at 2000 and raised to 4000 for the cells that enter a coverage claim; the first 2000 draws of the 4000-draw runs are the 2000-draw run).
**Methods.** OLS: `classical`, `ppi` (λ=1), `ppipp` (ppi-python default: one scalar λ for all coefficients), `ppipp_coord` (λ tuned for the reported coefficient: the strongest shipped variant, the reference below) are `ppi_ols_ci` itself. Recalibrated one-step estimators (cross-fitted, Wald from the empirical variances): **column (a)** the calibrator sees f only and X enters through the score as in PPI++ — `linear_f_xfit` (affine in f) and `isotonic_f_xfit`; **column (b)** the calibrator also learns the X-dependence from the labels — `linear_fx_xfit` (OLS on (1,f,X)) and `gbm_fx_xfit` (boosted trees on (f,X)). Quantiles (f only): all methods use the same test-inversion construction; `ppi` = the PPI quantile interval (λ=1; same construction as ppi-python's `ppi_quantile_ci`, checked in `scripts/e8_check_quantile.py` against ppi-python's `ppi_quantile_ci` at τ=.5, n=300, N=3000 on 200 draws: mean endpoint difference 2.3% (census_income) and 2.5% (gene_expression) of the width, coverage within the Monte Carlo error of the 200 draws, our mean width 1% (census_income) and 4% (gene_expression) below the shipped one (the grids differ), so the λ=1 reference is the shipped construction up to this difference; `results/e8_check_quantile.txt`); `ppipp` = **the PPI++ mean rule (λ̂(θ) from ppi-python's power tuning) applied to the indicators 1{Y ≤ θ} and inverted**, since ppi-python 0.2.3 ships no PPI++ quantile interval; `isotonic_xfit` and `linear_xfit` replace the threshold indicator 1{f ≤ θ} by a cross-fitted isotonic / affine regression of 1{Y ≤ θ} on f.
**Uncertainty:** coverage with 95% Wilson MC interval (±0.7 points at 4000 draws, ±1.0 at 2000; `cov_ok` = the interval contains 0.95); width ratios with paired-bootstrap CI over draws; verdict with the ±2% margin, ranked only if `cov_ok`. `ceiling_width_ratio` = the E1b population ceiling of the matching step at the same N/n (see E1b).

OLS coefficients, width ratio vs `ppipp_coord` (median / min / max over the coefficients; `ceiling` = E1b ceiling of that method's step at the same N/n; `verdict` = counts of coefficients by verdict vs `ppipp_coord`):

| dataset | n | N | method | coefs cov_ok | min_cov | ratio median | ratio_min | ratio_max | ceiling | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| census_education | 100 | 100 | gbm_fx_xfit | 1 | 0.925 | 1.076 | 1.065 | 1.080 | 0.892 | wider:1/no_coverage:3 |
| census_education | 100 | 100 | isotonic_f_xfit | 2 | 0.935 | 1.043 | 1.028 | 1.048 | 0.893 | wider:2/no_coverage:2 |
| census_education | 100 | 100 | linear_f_xfit | 1 | 0.930 | 1.025 | 1.014 | 1.029 | 0.893 | equivalent:1/no_coverage:3 |
| census_education | 100 | 100 | linear_fx_xfit | 2 | 0.932 | 1.034 | 1.023 | 1.040 | 0.893 | wider:2/no_coverage:2 |
| census_education | 100 | 100 | ppi | 3 | 0.941 | 1.173 | 1.143 | 1.188 |  | wider:3/no_coverage:1 |
| census_education | 100 | 100 | ppipp | 0 | 0.920 | 1.005 | 1.001 | 1.008 |  | no_coverage:4 |
| census_education | 100 | 1000 | gbm_fx_xfit | 1 | 0.926 | 1.160 | 1.148 | 1.167 | 0.793 | wider:1/no_coverage:3 |
| census_education | 100 | 1000 | isotonic_f_xfit | 2 | 0.935 | 1.070 | 1.055 | 1.075 | 0.795 | wider:2/no_coverage:2 |
| census_education | 100 | 1000 | linear_f_xfit | 2 | 0.936 | 1.026 | 1.020 | 1.029 | 0.795 | inconclusive:1/wider:1/no_coverage:2 |
| census_education | 100 | 1000 | linear_fx_xfit | 2 | 0.931 | 1.050 | 1.041 | 1.057 | 0.795 | wider:2/no_coverage:2 |
| census_education | 100 | 1000 | ppi | 2 | 0.934 | 1.017 | 1.012 | 1.022 |  | equivalent:2/no_coverage:2 |
| census_education | 100 | 1000 | ppipp | 1 | 0.918 | 1.005 | 0.999 | 1.008 |  | equivalent:1/no_coverage:3 |
| census_education | 300 | 300 | gbm_fx_xfit | 4 | 0.947 | 1.059 | 1.055 | 1.062 | 0.892 | wider:4 |
| census_education | 300 | 300 | isotonic_f_xfit | 4 | 0.948 | 1.019 | 1.012 | 1.021 | 0.893 | equivalent:3/wider:1 |
| census_education | 300 | 300 | linear_f_xfit | 4 | 0.949 | 1.008 | 1.004 | 1.010 | 0.893 | equivalent:4 |
| census_education | 300 | 300 | linear_fx_xfit | 4 | 0.948 | 1.011 | 1.007 | 1.013 | 0.893 | equivalent:4 |
| census_education | 300 | 300 | ppi | 3 | 0.948 | 1.151 | 1.129 | 1.162 |  | wider:3/no_coverage:1 |
| census_education | 300 | 300 | ppipp | 4 | 0.944 | 1.002 | 1.000 | 1.003 |  | equivalent:4 |
| census_education | 300 | 3000 | gbm_fx_xfit | 3 | 0.941 | 1.136 | 1.131 | 1.141 | 0.793 | wider:3/no_coverage:1 |
| census_education | 300 | 3000 | isotonic_f_xfit | 3 | 0.941 | 1.035 | 1.026 | 1.037 | 0.795 | wider:3/no_coverage:1 |
| census_education | 300 | 3000 | linear_f_xfit | 4 | 0.945 | 1.008 | 1.006 | 1.010 | 0.795 | equivalent:4 |
| census_education | 300 | 3000 | linear_fx_xfit | 2 | 0.941 | 1.016 | 1.013 | 1.018 | 0.795 | equivalent:2/no_coverage:2 |
| census_education | 300 | 3000 | ppi | 4 | 0.944 | 1.010 | 1.007 | 1.012 |  | equivalent:4 |
| census_education | 300 | 3000 | ppipp | 2 | 0.938 | 1.002 | 0.999 | 1.004 |  | equivalent:2/no_coverage:2 |
| census_education | 1000 | 1000 | gbm_fx_xfit | 4 | 0.946 | 1.032 | 1.029 | 1.033 | 0.892 | wider:4 |
| census_education | 1000 | 1000 | isotonic_f_xfit | 4 | 0.944 | 1.008 | 1.005 | 1.009 | 0.893 | equivalent:4 |
| census_education | 1000 | 1000 | linear_f_xfit | 4 | 0.945 | 1.002 | 1.001 | 1.003 | 0.893 | equivalent:4 |
| census_education | 1000 | 1000 | linear_fx_xfit | 4 | 0.945 | 1.003 | 1.002 | 1.004 | 0.893 | equivalent:4 |
| census_education | 1000 | 1000 | ppi | 4 | 0.948 | 1.141 | 1.123 | 1.150 |  | wider:4 |
| census_education | 1000 | 1000 | ppipp | 4 | 0.944 | 1.001 | 1.000 | 1.001 |  | equivalent:4 |
| census_education | 1000 | 10000 | gbm_fx_xfit | 4 | 0.945 | 1.077 | 1.071 | 1.081 | 0.793 | wider:4 |
| census_education | 1000 | 10000 | isotonic_f_xfit | 4 | 0.946 | 1.015 | 1.011 | 1.017 | 0.795 | equivalent:4 |
| census_education | 1000 | 10000 | linear_f_xfit | 4 | 0.946 | 1.002 | 1.002 | 1.003 | 0.795 | equivalent:4 |
| census_education | 1000 | 10000 | linear_fx_xfit | 4 | 0.945 | 1.005 | 1.004 | 1.005 | 0.795 | equivalent:4 |
| census_education | 1000 | 10000 | ppi | 4 | 0.947 | 1.007 | 1.005 | 1.008 |  | equivalent:4 |
| census_education | 1000 | 10000 | ppipp | 4 | 0.945 | 1.001 | 1.000 | 1.002 |  | equivalent:4 |
| census_income | 100 | 100 | gbm_fx_xfit | 1 | 0.880 | 1.051 | 1.049 | 1.053 | 0.946 | wider:1/no_coverage:1 |
| census_income | 100 | 100 | isotonic_f_xfit | 1 | 0.884 | 1.027 | 1.024 | 1.030 | 0.948 | wider:1/no_coverage:1 |
| census_income | 100 | 100 | linear_f_xfit | 1 | 0.878 | 1.008 | 1.008 | 1.009 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 100 | 100 | linear_fx_xfit | 1 | 0.880 | 1.015 | 1.014 | 1.016 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 100 | 100 | ppi | 0 | 0.921 | 1.098 | 1.096 | 1.100 |  | no_coverage:2 |
| census_income | 100 | 100 | ppipp | 1 | 0.878 | 1.002 | 1.000 | 1.003 |  | equivalent:1/no_coverage:1 |
| census_income | 100 | 1000 | gbm_fx_xfit | 0 | 0.876 | 1.107 | 1.102 | 1.113 | 0.894 | no_coverage:2 |
| census_income | 100 | 1000 | isotonic_f_xfit | 0 | 0.877 | 1.051 | 1.044 | 1.057 | 0.898 | no_coverage:2 |
| census_income | 100 | 1000 | linear_f_xfit | 0 | 0.875 | 1.006 | 1.004 | 1.008 | 0.899 | no_coverage:2 |
| census_income | 100 | 1000 | linear_fx_xfit | 0 | 0.875 | 1.021 | 1.018 | 1.025 | 0.898 | no_coverage:2 |
| census_income | 100 | 1000 | ppi | 0 | 0.870 | 1.011 | 1.010 | 1.011 |  | no_coverage:2 |
| census_income | 100 | 1000 | ppipp | 0 | 0.864 | 1.002 | 1.000 | 1.003 |  | no_coverage:2 |
| census_income | 300 | 300 | gbm_fx_xfit | 1 | 0.923 | 1.032 | 1.031 | 1.033 | 0.946 | wider:1/no_coverage:1 |
| census_income | 300 | 300 | isotonic_f_xfit | 1 | 0.924 | 1.004 | 1.002 | 1.006 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 300 | 300 | linear_f_xfit | 1 | 0.923 | 0.992 | 0.992 | 0.993 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 300 | 300 | linear_fx_xfit | 1 | 0.922 | 0.994 | 0.994 | 0.995 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 300 | 300 | ppi | 0 | 0.943 | 1.074 | 1.072 | 1.076 |  | no_coverage:2 |
| census_income | 300 | 300 | ppipp | 1 | 0.921 | 1.001 | 1.000 | 1.001 |  | equivalent:1/no_coverage:1 |
| census_income | 300 | 3000 | gbm_fx_xfit | 1 | 0.916 | 1.073 | 1.071 | 1.075 | 0.894 | wider:1/no_coverage:1 |
| census_income | 300 | 3000 | isotonic_f_xfit | 1 | 0.918 | 1.007 | 1.002 | 1.012 | 0.898 | equivalent:1/no_coverage:1 |
| census_income | 300 | 3000 | linear_f_xfit | 1 | 0.918 | 0.981 | 0.981 | 0.981 | 0.899 | equivalent:1/no_coverage:1 |
| census_income | 300 | 3000 | linear_fx_xfit | 1 | 0.918 | 0.986 | 0.985 | 0.987 | 0.898 | equivalent:1/no_coverage:1 |
| census_income | 300 | 3000 | ppi | 1 | 0.923 | 1.004 | 1.004 | 1.004 |  | equivalent:1/no_coverage:1 |
| census_income | 300 | 3000 | ppipp | 1 | 0.921 | 1.001 | 1.000 | 1.001 |  | equivalent:1/no_coverage:1 |
| census_income | 1000 | 1000 | gbm_fx_xfit | 1 | 0.942 | 1.013 | 1.013 | 1.013 | 0.946 | equivalent:1/no_coverage:1 |
| census_income | 1000 | 1000 | isotonic_f_xfit | 1 | 0.941 | 0.992 | 0.991 | 0.993 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 1000 | 1000 | linear_f_xfit | 1 | 0.942 | 0.987 | 0.987 | 0.987 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 1000 | 1000 | linear_fx_xfit | 1 | 0.943 | 0.987 | 0.987 | 0.987 | 0.948 | equivalent:1/no_coverage:1 |
| census_income | 1000 | 1000 | ppi | 0 | 0.958 | 1.065 | 1.064 | 1.066 |  | no_coverage:2 |
| census_income | 1000 | 1000 | ppipp | 2 | 0.944 | 1.000 | 1.000 | 1.000 |  | equivalent:2 |
| census_income | 1000 | 10000 | gbm_fx_xfit | 1 | 0.937 | 1.033 | 1.033 | 1.034 | 0.894 | wider:1/no_coverage:1 |
| census_income | 1000 | 10000 | isotonic_f_xfit | 1 | 0.942 | 0.984 | 0.981 | 0.986 | 0.898 | equivalent:1/no_coverage:1 |
| census_income | 1000 | 10000 | linear_f_xfit | 1 | 0.941 | 0.972 | 0.971 | 0.972 | 0.899 | narrower:1/no_coverage:1 |
| census_income | 1000 | 10000 | linear_fx_xfit | 1 | 0.943 | 0.973 | 0.972 | 0.973 | 0.898 | narrower:1/no_coverage:1 |
| census_income | 1000 | 10000 | ppi | 2 | 0.945 | 1.002 | 1.002 | 1.002 |  | equivalent:2 |
| census_income | 1000 | 10000 | ppipp | 1 | 0.942 | 1.000 | 1.000 | 1.000 |  | equivalent:1/no_coverage:1 |
| census_income | 3000 | 3000 | gbm_fx_xfit | 2 | 0.944 | 0.994 | 0.993 | 0.994 | 0.946 | equivalent:2 |
| census_income | 3000 | 3000 | isotonic_f_xfit | 2 | 0.944 | 0.987 | 0.987 | 0.988 | 0.948 | equivalent:2 |
| census_income | 3000 | 3000 | linear_f_xfit | 2 | 0.946 | 0.985 | 0.985 | 0.985 | 0.948 | equivalent:2 |
| census_income | 3000 | 3000 | linear_fx_xfit | 2 | 0.945 | 0.985 | 0.985 | 0.985 | 0.948 | equivalent:2 |
| census_income | 3000 | 3000 | ppi | 0 | 0.961 | 1.062 | 1.061 | 1.063 |  | no_coverage:2 |
| census_income | 3000 | 3000 | ppipp | 2 | 0.946 | 1.000 | 1.000 | 1.000 |  | equivalent:2 |
| census_income | 3000 | 9000 | gbm_fx_xfit | 2 | 0.946 | 0.991 | 0.990 | 0.992 | 0.915 | equivalent:2 |
| census_income | 3000 | 9000 | isotonic_f_xfit | 2 | 0.944 | 0.980 | 0.979 | 0.981 | 0.918 | narrower:1/equivalent:1 |
| census_income | 3000 | 9000 | linear_f_xfit | 2 | 0.946 | 0.976 | 0.975 | 0.976 | 0.919 | narrower:2 |
| census_income | 3000 | 9000 | linear_fx_xfit | 2 | 0.946 | 0.976 | 0.976 | 0.976 | 0.918 | narrower:2 |
| census_income | 3000 | 9000 | ppi | 2 | 0.953 | 1.011 | 1.011 | 1.011 |  | equivalent:2 |
| census_income | 3000 | 9000 | ppipp | 2 | 0.948 | 1.000 | 1.000 | 1.000 |  | equivalent:2 |

Coverage of the shipped references (min over coefficients):

| dataset | n | N | ppipp | ppipp_coord |
|---|---|---|---|---|
| census_education | 100 | 100 | 0.920 | 0.918 |
| census_education | 100 | 1000 | 0.918 | 0.912 |
| census_education | 300 | 300 | 0.944 | 0.942 |
| census_education | 300 | 3000 | 0.938 | 0.934 |
| census_education | 1000 | 1000 | 0.944 | 0.944 |
| census_education | 1000 | 10000 | 0.945 | 0.946 |
| census_income | 100 | 100 | 0.878 | 0.875 |
| census_income | 100 | 1000 | 0.864 | 0.862 |
| census_income | 300 | 300 | 0.921 | 0.921 |
| census_income | 300 | 3000 | 0.921 | 0.920 |
| census_income | 1000 | 1000 | 0.944 | 0.944 |
| census_income | 1000 | 10000 | 0.942 | 0.940 |
| census_income | 3000 | 3000 | 0.946 | 0.947 |
| census_income | 3000 | 9000 | 0.948 | 0.948 |

Quantiles at an atom of Y (`atom_flag`, see E1b): the test-inversion interval used here for every method does not cover the pool quantile (ppi-python's `ppi_quantile_ci` uses the same inversion; its check on atoms was not run),  and these cells get verdict `estimand_at_atom` and are not ranked (appendix table in the paper):

| dataset | estimand | method | cells | min_cov | max_cov |
|---|---|---|---|---|---|
| census_education | quantile_0.25 | classical | 6 | 0.431 | 0.568 |
| census_education | quantile_0.25 | isotonic_xfit | 6 | 0.438 | 0.534 |
| census_education | quantile_0.25 | ppi | 6 | 0.305 | 0.790 |
| census_education | quantile_0.25 | ppipp | 6 | 0.337 | 0.509 |
| census_education | quantile_0.5 | classical | 6 | 0.160 | 0.553 |
| census_education | quantile_0.5 | isotonic_xfit | 6 | 0.127 | 0.527 |
| census_education | quantile_0.5 | ppi | 6 | 0.166 | 0.837 |
| census_education | quantile_0.5 | ppipp | 6 | 0.121 | 0.550 |
| census_education | quantile_0.75 | classical | 6 | 0.042 | 0.183 |
| census_education | quantile_0.75 | isotonic_xfit | 6 | 0.042 | 0.172 |
| census_education | quantile_0.75 | ppi | 6 | 0.044 | 0.311 |
| census_education | quantile_0.75 | ppipp | 6 | 0.026 | 0.092 |
| census_income | quantile_0.25 | classical | 6 | 0.886 | 0.993 |
| census_income | quantile_0.25 | isotonic_xfit | 6 | 0.883 | 1.000 |
| census_income | quantile_0.25 | ppi | 6 | 0.651 | 0.942 |
| census_income | quantile_0.25 | ppipp | 6 | 0.756 | 0.891 |

Quantiles (non-atom rows), width ratio vs `ppipp` (the PPI++ mean rule on the indicators; for gene_expression τ=.25 the control variate 1{f ≤ q} is constant so `ppipp` = classical); `trunc` = fraction of draws whose accepted θ-set touched the grid boundary; `ceiling` = E1b ceiling (`isotonic_xfit` only):

| dataset | estimand | n | N | method | coverage | cov_ok | ratio | ratio_lo | ratio_hi | ceiling | verdict | trunc | ppipp_cov |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| census_income | quantile_0.5 | 100 | 100 | isotonic_xfit | 0.947 | True | 0.985 | 0.981 | 0.989 | 0.975 | equivalent | 0.000 | 0.948 |
| census_income | quantile_0.5 | 100 | 100 | linear_xfit | 0.948 | True | 1.029 | 1.024 | 1.034 |  | wider | 0.000 | 0.948 |
| census_income | quantile_0.5 | 100 | 100 | ppi | 0.962 | False | 1.511 | 1.499 | 1.523 |  | no_coverage | 0.001 | 0.948 |
| census_income | quantile_0.5 | 100 | 1000 | isotonic_xfit | 0.943 | False | 0.963 | 0.958 | 0.969 | 0.939 | no_coverage | 0.000 | 0.951 |
| census_income | quantile_0.5 | 100 | 1000 | linear_xfit | 0.946 | True | 1.060 | 1.053 | 1.066 |  | wider | 0.000 | 0.951 |
| census_income | quantile_0.5 | 100 | 1000 | ppi | 0.963 | False | 1.175 | 1.168 | 1.182 |  | no_coverage | 0.000 | 0.951 |
| census_income | quantile_0.5 | 300 | 300 | isotonic_xfit | 0.950 | True | 0.979 | 0.977 | 0.982 | 0.975 | inconclusive | 0.000 | 0.949 |
| census_income | quantile_0.5 | 300 | 300 | linear_xfit | 0.955 | True | 1.024 | 1.020 | 1.027 |  | wider | 0.000 | 0.949 |
| census_income | quantile_0.5 | 300 | 300 | ppi | 0.959 | False | 1.450 | 1.440 | 1.458 |  | no_coverage | 0.000 | 0.949 |
| census_income | quantile_0.5 | 300 | 3000 | isotonic_xfit | 0.951 | True | 0.949 | 0.945 | 0.954 | 0.939 | narrower | 0.000 | 0.951 |
| census_income | quantile_0.5 | 300 | 3000 | linear_xfit | 0.951 | True | 1.052 | 1.047 | 1.057 |  | wider | 0.000 | 0.951 |
| census_income | quantile_0.5 | 300 | 3000 | ppi | 0.955 | True | 1.140 | 1.135 | 1.145 |  | wider | 0.000 | 0.951 |
| census_income | quantile_0.5 | 1000 | 1000 | isotonic_xfit | 0.951 | True | 0.977 | 0.974 | 0.980 | 0.975 | narrower | 0.000 | 0.949 |
| census_income | quantile_0.5 | 1000 | 1000 | linear_xfit | 0.952 | True | 1.027 | 1.024 | 1.031 |  | wider | 0.000 | 0.949 |
| census_income | quantile_0.5 | 1000 | 1000 | ppi | 0.948 | True | 1.450 | 1.442 | 1.456 |  | wider | 0.000 | 0.949 |
| census_income | quantile_0.5 | 1000 | 10000 | isotonic_xfit | 0.944 | True | 0.938 | 0.934 | 0.941 | 0.939 | narrower | 0.000 | 0.951 |
| census_income | quantile_0.5 | 1000 | 10000 | linear_xfit | 0.946 | True | 1.060 | 1.056 | 1.065 |  | wider | 0.000 | 0.951 |
| census_income | quantile_0.5 | 1000 | 10000 | ppi | 0.953 | True | 1.141 | 1.136 | 1.145 |  | wider | 0.000 | 0.951 |
| census_income | quantile_0.75 | 100 | 100 | isotonic_xfit | 0.951 | True | 0.987 | 0.983 | 0.991 | 0.967 | equivalent | 0.000 | 0.948 |
| census_income | quantile_0.75 | 100 | 100 | linear_xfit | 0.949 | True | 0.980 | 0.976 | 0.985 |  | inconclusive | 0.000 | 0.948 |
| census_income | quantile_0.75 | 100 | 100 | ppi | 0.968 | False | 1.410 | 1.400 | 1.421 |  | no_coverage | 0.002 | 0.948 |
| census_income | quantile_0.75 | 100 | 1000 | isotonic_xfit | 0.945 | True | 0.956 | 0.950 | 0.962 | 0.927 | narrower | 0.000 | 0.951 |
| census_income | quantile_0.75 | 100 | 1000 | linear_xfit | 0.946 | True | 0.946 | 0.940 | 0.951 |  | narrower | 0.000 | 0.951 |
| census_income | quantile_0.75 | 100 | 1000 | ppi | 0.971 | False | 1.175 | 1.169 | 1.182 |  | no_coverage | 0.000 | 0.951 |
| census_income | quantile_0.75 | 300 | 300 | isotonic_xfit | 0.945 | True | 0.974 | 0.971 | 0.978 | 0.967 | narrower | 0.000 | 0.949 |
| census_income | quantile_0.75 | 300 | 300 | linear_xfit | 0.947 | True | 0.975 | 0.972 | 0.979 |  | narrower | 0.000 | 0.949 |
| census_income | quantile_0.75 | 300 | 300 | ppi | 0.961 | False | 1.440 | 1.431 | 1.449 |  | no_coverage | 0.001 | 0.949 |
| census_income | quantile_0.75 | 300 | 3000 | isotonic_xfit | 0.942 | False | 0.940 | 0.935 | 0.944 | 0.927 | no_coverage | 0.000 | 0.942 |
| census_income | quantile_0.75 | 300 | 3000 | linear_xfit | 0.940 | False | 0.941 | 0.936 | 0.945 |  | no_coverage | 0.000 | 0.942 |
| census_income | quantile_0.75 | 300 | 3000 | ppi | 0.955 | True | 1.161 | 1.155 | 1.166 |  | wider | 0.000 | 0.942 |
| census_income | quantile_0.75 | 1000 | 1000 | isotonic_xfit | 0.941 | False | 0.967 | 0.964 | 0.970 | 0.967 | no_coverage | 0.000 | 0.940 |
| census_income | quantile_0.75 | 1000 | 1000 | linear_xfit | 0.942 | False | 0.972 | 0.969 | 0.975 |  | no_coverage | 0.000 | 0.940 |
| census_income | quantile_0.75 | 1000 | 1000 | ppi | 0.948 | True | 1.433 | 1.426 | 1.441 |  | wider | 0.001 | 0.940 |
| census_income | quantile_0.75 | 1000 | 10000 | isotonic_xfit | 0.938 | False | 0.940 | 0.936 | 0.944 | 0.927 | no_coverage | 0.000 | 0.937 |
| census_income | quantile_0.75 | 1000 | 10000 | linear_xfit | 0.938 | False | 0.949 | 0.945 | 0.952 |  | no_coverage | 0.000 | 0.937 |
| census_income | quantile_0.75 | 1000 | 10000 | ppi | 0.950 | True | 1.137 | 1.133 | 1.142 |  | wider | 0.000 | 0.937 |
| gene_expression | quantile_0.25 | 100 | 100 | isotonic_xfit | 0.952 | True | 0.824 | 0.819 | 0.830 | 0.839 | narrower | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 100 | 100 | linear_xfit | 0.954 | True | 0.890 | 0.885 | 0.895 |  | narrower | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 100 | 100 | ppi | 0.949 | True | 1.129 | 1.120 | 1.139 |  | wider | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 100 | 1000 | isotonic_xfit | 0.951 | True | 0.673 | 0.666 | 0.679 | 0.680 | narrower | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 100 | 1000 | linear_xfit | 0.954 | True | 0.809 | 0.804 | 0.814 |  | narrower | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 100 | 1000 | ppi | 0.948 | True | 1.001 | 0.999 | 1.003 |  | equivalent | 0.000 | 0.948 |
| gene_expression | quantile_0.25 | 300 | 300 | isotonic_xfit | 0.947 | True | 0.842 | 0.839 | 0.846 | 0.839 | narrower | 0.000 | 0.941 |
| gene_expression | quantile_0.25 | 300 | 300 | linear_xfit | 0.953 | True | 0.914 | 0.910 | 0.917 |  | narrower | 0.000 | 0.941 |
| gene_expression | quantile_0.25 | 300 | 300 | ppi | 0.941 | False | 1.002 | 1.001 | 1.003 |  | no_coverage | 0.000 | 0.941 |
| gene_expression | quantile_0.25 | 300 | 3000 | isotonic_xfit | 0.948 | True | 0.685 | 0.681 | 0.689 | 0.680 | finite_pop_demo | 0.000 | 0.950 |
| gene_expression | quantile_0.25 | 300 | 3000 | linear_xfit | 0.953 | True | 0.834 | 0.830 | 0.838 |  | finite_pop_demo | 0.000 | 0.950 |
| gene_expression | quantile_0.25 | 300 | 3000 | ppi | 0.950 | True | 1.000 | 1.000 | 1.000 |  | finite_pop_demo | 0.000 | 0.950 |
| gene_expression | quantile_0.25 | 1000 | 1000 | isotonic_xfit | 0.953 | True | 0.834 | 0.832 | 0.837 | 0.839 | narrower | 0.000 | 0.953 |
| gene_expression | quantile_0.25 | 1000 | 1000 | linear_xfit | 0.955 | True | 0.907 | 0.905 | 0.909 |  | narrower | 0.000 | 0.953 |
| gene_expression | quantile_0.25 | 1000 | 1000 | ppi | 0.953 | True | 1.000 | 1.000 | 1.000 |  | equivalent | 0.000 | 0.953 |
| gene_expression | quantile_0.5 | 100 | 100 | isotonic_xfit | 0.954 | True | 0.889 | 0.884 | 0.895 | 0.898 | narrower | 0.000 | 0.951 |
| gene_expression | quantile_0.5 | 100 | 100 | linear_xfit | 0.956 | True | 0.933 | 0.928 | 0.937 |  | narrower | 0.000 | 0.951 |
| gene_expression | quantile_0.5 | 100 | 100 | ppi | 0.978 | False | 1.344 | 1.334 | 1.353 |  | no_coverage | 0.000 | 0.951 |
| gene_expression | quantile_0.5 | 100 | 1000 | isotonic_xfit | 0.950 | True | 0.687 | 0.680 | 0.694 | 0.702 | narrower | 0.000 | 0.965 |
| gene_expression | quantile_0.5 | 100 | 1000 | linear_xfit | 0.957 | False | 0.813 | 0.807 | 0.819 |  | no_coverage | 0.000 | 0.965 |
| gene_expression | quantile_0.5 | 100 | 1000 | ppi | 0.982 | False | 1.101 | 1.097 | 1.106 |  | no_coverage | 0.000 | 0.965 |
| gene_expression | quantile_0.5 | 300 | 300 | isotonic_xfit | 0.956 | True | 0.888 | 0.883 | 0.893 | 0.898 | narrower | 0.000 | 0.956 |
| gene_expression | quantile_0.5 | 300 | 300 | linear_xfit | 0.958 | False | 0.938 | 0.934 | 0.942 |  | no_coverage | 0.000 | 0.956 |
| gene_expression | quantile_0.5 | 300 | 300 | ppi | 0.968 | False | 1.393 | 1.384 | 1.402 |  | no_coverage | 0.000 | 0.956 |
| gene_expression | quantile_0.5 | 300 | 3000 | isotonic_xfit | 0.944 | True | 0.687 | 0.680 | 0.692 | 0.702 | finite_pop_demo | 0.000 | 0.959 |
| gene_expression | quantile_0.5 | 300 | 3000 | linear_xfit | 0.953 | True | 0.834 | 0.828 | 0.840 |  | finite_pop_demo | 0.000 | 0.959 |
| gene_expression | quantile_0.5 | 300 | 3000 | ppi | 0.968 | False | 1.119 | 1.114 | 1.123 |  | finite_pop_demo | 0.000 | 0.959 |
| gene_expression | quantile_0.5 | 1000 | 1000 | isotonic_xfit | 0.954 | True | 0.896 | 0.893 | 0.900 | 0.898 | narrower | 0.000 | 0.956 |
| gene_expression | quantile_0.5 | 1000 | 1000 | linear_xfit | 0.953 | True | 0.948 | 0.945 | 0.951 |  | narrower | 0.000 | 0.956 |
| gene_expression | quantile_0.5 | 1000 | 1000 | ppi | 0.958 | False | 1.412 | 1.404 | 1.419 |  | no_coverage | 0.000 | 0.956 |
| gene_expression | quantile_0.75 | 100 | 100 | isotonic_xfit | 0.950 | True | 0.951 | 0.946 | 0.956 | 0.958 | narrower | 0.000 | 0.950 |
| gene_expression | quantile_0.75 | 100 | 100 | linear_xfit | 0.952 | True | 0.999 | 0.994 | 1.004 |  | equivalent | 0.000 | 0.950 |
| gene_expression | quantile_0.75 | 100 | 100 | ppi | 0.964 | False | 1.588 | 1.575 | 1.600 |  | no_coverage | 0.000 | 0.950 |
| gene_expression | quantile_0.75 | 100 | 1000 | isotonic_xfit | 0.942 | False | 0.844 | 0.836 | 0.852 | 0.854 | no_coverage | 0.000 | 0.953 |
| gene_expression | quantile_0.75 | 100 | 1000 | linear_xfit | 0.952 | True | 1.001 | 0.993 | 1.010 |  | equivalent | 0.000 | 0.953 |
| gene_expression | quantile_0.75 | 100 | 1000 | ppi | 0.968 | False | 1.199 | 1.191 | 1.208 |  | no_coverage | 0.000 | 0.953 |
| gene_expression | quantile_0.75 | 300 | 300 | isotonic_xfit | 0.956 | True | 0.952 | 0.949 | 0.956 | 0.958 | narrower | 0.000 | 0.960 |
| gene_expression | quantile_0.75 | 300 | 300 | linear_xfit | 0.960 | False | 1.004 | 1.000 | 1.008 |  | no_coverage | 0.000 | 0.960 |
| gene_expression | quantile_0.75 | 300 | 300 | ppi | 0.961 | False | 1.560 | 1.550 | 1.570 |  | no_coverage | 0.001 | 0.960 |
| gene_expression | quantile_0.75 | 300 | 3000 | isotonic_xfit | 0.951 | True | 0.851 | 0.845 | 0.857 | 0.854 | finite_pop_demo | 0.000 | 0.954 |
| gene_expression | quantile_0.75 | 300 | 3000 | linear_xfit | 0.952 | True | 1.015 | 1.009 | 1.022 |  | finite_pop_demo | 0.000 | 0.954 |
| gene_expression | quantile_0.75 | 300 | 3000 | ppi | 0.965 | False | 1.159 | 1.154 | 1.165 |  | finite_pop_demo | 0.000 | 0.954 |
| gene_expression | quantile_0.75 | 1000 | 1000 | isotonic_xfit | 0.952 | True | 0.956 | 0.954 | 0.959 | 0.958 | narrower | 0.000 | 0.952 |
| gene_expression | quantile_0.75 | 1000 | 1000 | linear_xfit | 0.951 | True | 1.007 | 1.004 | 1.010 |  | equivalent | 0.000 | 0.952 |
| gene_expression | quantile_0.75 | 1000 | 1000 | ppi | 0.952 | True | 1.526 | 1.518 | 1.533 |  | wider | 0.001 | 0.952 |

Reading:
(1) Quantiles (information set f, non-atom estimands): census_income: `isotonic_xfit` is `narrower` than `ppipp` in 5 of 12 (τ, n, N) cells (ratio 0.938–0.977, within 0.029 of its E1b ceiling at most); 4 cell(s) are `no_coverage` (coverage 0.938–0.943), where no width is ranked; gene_expression: `isotonic_xfit` is `narrower` than `ppipp` in 11 of 12 (τ, n, N) cells (ratio 0.673–0.956, within 0.015 of its E1b ceiling at most); 1 cell(s) are `no_coverage` (coverage 0.942–0.942), where no width is ranked. `ppi` (λ=1) vs `ppipp`: no_coverage 14, wider 8, equivalent 2 cells (smallest ratio 1.000).
(2) `isotonic_xfit` vs `linear_xfit` on the 16 cells where both cover: the monotone calibrator is narrower than the affine one in 14 of them (the affine calibrator is `narrower` than `ppipp` in 8 of 24 cells).
(3) gene_expression τ=.25: the PPI control variate 1{f ≤ q} is constant on the pool, so `ppipp` is the classical interval and the gain measures what the learned monotone calibrator adds over *no* use of f, not over a PPI++ that uses f.
(4) OLS coefficients (column (a) = `linear_f_xfit`, `isotonic_f_xfit`; column (b) = `linear_fx_xfit`, `gbm_fx_xfit`): census_education: coefficient-cells `narrower` than `ppipp_coord` — `gbm_fx_xfit` 0/24; `isotonic_f_xfit` 0/24; `linear_f_xfit` 0/24; `linear_fx_xfit` 0/24; census_income: coefficient-cells `narrower` than `ppipp_coord` — `gbm_fx_xfit` 0/16; `isotonic_f_xfit` 1/16 (ratio 0.979–0.979, n = 3000, N/n = 3); `linear_f_xfit` 3/16 (ratio 0.971–0.976, n = 1000, 3000, N/n = 3, 10); `linear_fx_xfit` 3/16 (ratio 0.973–0.976, n = 1000, 3000, N/n = 3, 10). A `narrower` verdict needs the cell to cover (`cov_ok`) and the paired ratio CI to lie below 1 − 2%; the ceiling of the matching step (E1b) is the bound, not a promise.
(5) Crossover n, read from the file: column (a): first `narrower` cell at n = 1000; column (b): first `narrower` cell at n = 1000. Median paired ratio vs `ppipp_coord` over all cells at n = 1000: column (a) 1.002, column (b) 1.009; at n = 100: 1.028 and 1.053.
(5b) n = 3000 (census_income, N/n = 1 and 3, 4000 draws, `ppipp_coord` is `cov_ok` in all 4 cells; the population ceilings are 0.946/0.950 at N/n = 1 and 0.915/0.923 at N/n = 3 for the affine step): ratio to `ppipp_coord` `gbm_fx_xfit` 0.990–0.994; `isotonic_f_xfit` 0.979–0.988; `linear_f_xfit` 0.975–0.985; `linear_fx_xfit` 0.976–0.985. Share of the ceiling gap realised, (1 − ratio)/(1 − ceiling): at n = 3000 0.27 to 0.32 for the affine calibrators, 0.22 to 0.27 isotonic, 0.09 to 0.13 boosted trees; at n = 1000, N/n = 10: 0.26 to 0.30, 0.13 to 0.19, -0.32 to -0.31. Going from n = 1000 to 3000 does not take the estimators to the ceiling: the affine ones realise about 0.3 of the gap at both sizes.
(6) Reference coverage: `ppipp_coord` is `cov_ok` in 24 of 40 OLS coefficient-cells (n = 100: 2 of 12; n = 300: 7 of 12; n = 1000: 11 of 12; n = 3000: 4 of 4); a Wald OLS interval that under-covers is not ranked, whatever its width.
(7) Coverage-matched width of the quantile rows (`scripts/e8_matched_quantile.py`; same 4000 draws as the delivered rows). Each method's interval is recomputed at a multiplier z (grid, interval = {θ: |H(θ) − τ| ≤ z·se(θ)}, hull of the accepted grid points as in the delivered interval) and the z at which the interval's own coverage of the pool quantile is 0.95 (monotone envelope of the coverage over the z grid, linear interpolation) is used for that method; the matched width is the mean width at that z, the matched ratio is isotonic_xfit over `ppipp` at their own z95 (ratio CI by bootstrap over draws with both z95 re-estimated). A cell whose coverage does not reach 0.95 on the grid is `cannot_match`. The matching is on the coverage of the delivered interval, not on the |t*| test at the pool quantile (those z95 are kept as `z95_t`, diagnostic: they differ because the interval is a hull and can contain the quantile where t* rejects it). census_income: matched ratio 0.939–1.001 over 12 cells (4 with the CI below 0.98, i.e. `narrower` at matched coverage; 0 not matchable); over the 8 cells where both methods are `cov_ok` at the nominal z: 0.948–0.986 (nominal 0.938–0.987); matched minus nominal ratio -0.020 to +0.038 (largest: quantile_0.5, n = 100, N = 1000, nominal 0.963 → matched 1.001); z at matched coverage 1.95–2.08; `ppipp` over-covers (Wilson lower bound above .95) in 0 of them; gene_expression: matched ratio 0.663–0.957 over 12 cells (12 with the CI below 0.98, i.e. `narrower` at matched coverage; 0 not matchable); over the 8 cells where both methods are `cov_ok` at the nominal z: 0.663–0.957 (nominal 0.673–0.956); matched minus nominal ratio -0.017 to +0.071 (largest: quantile_0.5, n = 100, N = 1000, nominal 0.687 → matched 0.758); z at matched coverage 1.90–2.03; `ppipp` over-covers (Wilson lower bound above .95) in 2 of them.
(8) Label-only plug-in of the quantile ceiling (`scripts/e8_diag_quantile.py`, the quantile counterpart of the mean diagnostic: from the n labeled pairs only, labeled-sample quantile, cross-fitted gap between the best affine function of 1{f ≤ q} and the isotonic calibrator, plugged into the width-ratio formula; median over the 4000 draws): census_income: predicted minus measured ratio -0.007 to +0.008 (median +0.001) over 12 cells; predicted median ≤ 0.98 in 10 cells, of which 5 are `narrower`, 4 `no_coverage`, 1 other; predicted median > 0.98 in 2 cells (0 `narrower`); gene_expression: predicted minus measured ratio +0.002 to +0.050 (median +0.014) over 12 cells; predicted median ≤ 0.98 in 12 cells, of which 11 are `narrower`, 1 `no_coverage`, 0 other; predicted median > 0.98 in 0 cells (0 `narrower`).
(9) Ratio against the E1b ceiling (`quantile_ceiling.csv`, one row per non-atom, non-demonstration cell of `isotonic_xfit`; ceiling = pool-level V_eff/V_PPI++ for the monotone class through 10-fold out-of-fold calibrators, its interval a bootstrap over pool rows only, so it carries no draw-to-draw uncertainty of a finite-n interval and is a plug-in estimate, not an exact bound that a finite-n interval cannot cross): census_income: nominal ratio below the E1b ceiling in 1 of 12 cells (by at most 0.001; upper end of the ratio interval below the lower end of the ceiling interval in 0); matched ratio below it in 4 of 12 (separated by the intervals in 0); gene_expression: nominal ratio below the E1b ceiling in 11 of 12 cells (by at most 0.015; upper end of the ratio interval below the lower end of the ceiling interval in 6); matched ratio below it in 9 of 12 (separated by the intervals in 0). A finite-n ratio below the ceiling is therefore possible and occurs; the mechanism is not isolated here.

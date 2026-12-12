# DESIGN RECORD (written before the full grids are launched)

Status at writing: only (i) the population profile of the sources (`results/profile.csv`: rho^2, eta^2 of full datasets —
no interval outcomes), (ii) a 10-replicate timing pilot (0.05–0.13 s per replicate with all methods; no coverage/width
aggregated), and (iii) the check that our PPI/PPI++/classical code equals ppi-python 0.2.3 (max endpoint diff 6e-17) have
been run. Seeing the profile BEFORE writing this record is disclosed: it showed that for the nine stock predictors
eta^2 - rho^2 is small (<= 0.023 in-sample, ~0 cross-validated), which is why semi-synthetic / trained-predictor sources
were added to the plan (they are labelled as such everywhere).

## Question
With labeled set (n), unlabeled set (N) and a frozen predictor f fixed, and nominal 95% coverage required: by how much
can the CLT interval for a population mean E[Y] be shortened relative to PPI++ (power-tuned PPI), when we are allowed to
post-process f using the labeled data (calibration E[Y|f]), and when is there no gain?
Estimand: theta = E[Y] (the base case of PPI; the efficiency bound is explicit; each dataset has a natural mean, e.g.
share of spiral galaxies). Only the *mean* is studied; quantiles/regression are not (stated as limitation).

## Estimators (definitions fixed; code: code/ppilib.py)
All intervals est +/- 1.96*se; sd with ddof=0, lambda clipped to [0,1] (ppi-python conventions).
- classical: mean(Y) (labeled only).
- ppi: lambda=1 PPI.  ppipp: PPI++ with data-driven lambda (primary existing comparator).
- strat5: post-stratified PPI, 5 equal-mass strata of pooled f (Fisch et al.-style; labels are iid so post-stratified).
- cal_iso (PRIMARY PROPOSED): K=10-fold cross-fitted isotonic calibrator g=m_hat(f); labeled point gets the calibrator
  trained on the other folds, unlabeled points the average of the K calibrators; then PPI++ (lambda-hat) applied to g.
- cal_bin (10 equal-mass bins, B=max(2,min(10,n_train//10))), cal_poly3 (cubic polynomial in f, f clipped to the training
  range), cal_lin (cross-fitted linear = PPI++ re-estimated), cal_iso_lam1 (lambda=1), cal_iso_insample (no cross-fit,
  ablation), oracle (calibration function fixed from the full population / known truth; reference only, NOT a method).
Theory (to be checked): with w=N/(N+n), eta^2=Var(E[Y|f])/Var(Y), rho^2=corr(Y,f)^2, the asymptotic variance is
Var(Y)(1-w*rho^2)/n for PPI++ and Var(Y)(1-w*eta^2)/n for the calibrated estimator (efficiency bound for estimators using only
f), so the width ratio is r*=sqrt((1-w eta^2)/(1-w rho^2)).

## Sources (population = DGP; all draws i.i.d. with replacement from the empirical distribution for real data)
- S-real (stock predictors): galaxies, forest, alphafold, gene_expression, census_income, census_healthcare, census_education.
- S-binary (binary predictor): plankton (2013 labeled part only), ballots (1027 labeled).
- S-trained (we train a frozen predictor on disjoint data; code/build_fixed_predictors.py): housing_bal, housing_reg, wine_xfer.
- S-distorted (semi-synthetic: monotone distortion of a real predictor; gains are by construction): galaxies@oc3, galaxies@uc3,
  alphafold@oc3, census_healthcare@oc3, forest@oc3, gene_expression@exp, census_education@exp, census_income@exp.
- S-synth (known truth): synB_b{1,2,0.5,0.25} (binary Y, logistic miscalibration), synG_c{0,0.5,1,2} (Gaussian, c>0 gives a
  NON-monotone calibration curve, which isotonic cannot represent).
- Shift stress test: plankton_shift (L from 2013, U from 2014, target = 2014 mean).
eta^2 for empirical sources: use cross-validated eta2_cv (in profile.csv), because in-sample isotonic eta^2 is inflated when P is
small (forest: 0.312 in-sample vs 0.282 cv). The `oracle` for empirical sources is the in-sample population isotonic fit, hence
optimistic for small P (forest, wine_xfer, ballots); disclose in the paper.

## Grid, replicates, seeds
- Main grid ("G1"): all sources above except plankton_shift; n in {50,100,200,500,1000,2000} (n <= P/4: forest and
  ballots only n in {50,100,200}); N=5000. R=5000 replicates per cell. Seeds: SeedSequence([20261122, crc32(cell), rep]) —
  a replicate re-randomises the labeled draw, the unlabeled draw, the fold assignment, and (synthetic) the Y draw. Methods share
  data in a replicate (common random numbers).
- N sweep ("G2"): n=500, N in {50,250,500,2000,5000,50000} for synB_b2, synG_c1, galaxies@oc3, gene_expression@exp, galaxies (R=5000).
- Shift ("G3"): plankton_shift, n in {100,500,2000}, N=5000, R=5000.
- Real-data demonstration ("G4"): ballots with its actual 1027 labels and 78,150 unlabeled predictions; no truth => widths only.
- Secondary extension ("G5", uses X and so goes beyond f-only; run only after G1–G4 are in the paper): census_{income,
  healthcare,education} with calibrators that also see X (HistGradientBoosting on (f,X), OLS on (f,X)); n in {200,1000,2000},
  N=5000, R=1000. Defined fully before launch of G5 in a RULE addendum below.
Power: R=5000 gives SE(coverage) ~= 0.31 pts at 0.95; paired log-width-ratio SE per cell is computed from replicate pairs.

## Hypotheses and decision rules (primary comparison: cal_iso vs ppipp, paired mean log width ratio, 95% CI = +/-1.96 SE)
Let ratio = exp(mean over reps of log(width_cal/width_ppipp)); "gain" = 1 - ratio.
| id | hypothesis | cells | statistic / rule | testable? |
|----|-----------|-------|------------------|-----------|
| H1 | Asymptotic width ratio of the *oracle* to ppipp equals r*(w,eta^2,rho^2) | synth + S-distorted + S-trained + S-real, n>=500, G1 and G2 | supported if |oracle/ppipp (obs) - r*| <= 0.01 in >=80% of such cells | y |
| H2 | Gain exists when calibration is nonlinear & monotone: eta^2-rho^2>=0.03 | synB_b2, S-distorted, housing_bal | at n>=500: ratio<1 and CI excludes 1 in >=80% of those cells | y |
| H2b | Isotonic gives no gain for non-monotone calibration (synG_c>0) while cal_bin/cal_poly3 do | synG_c0.5,1,2 | cal_iso ratio CI includes >= 0.98; cal_poly3 ratio < 1 at n>=500 | y |
| H3 | No practical gain (<2%) when f is binary or already calibrated-linear | plankton, ballots, synB_b1, synG_c0, S-real with eta2_cv-rho2<0.01 | at n=200 (ballots/forest) or 2000: upper end of gain CI < 0.02 | y |
| H4 | Small-n cost: at n<=100 cal_iso is no shorter than ppipp unless eta^2-rho^2 is large | all | descriptive: report smallest n with ratio<1 ("break-even n") per source | y |
| H5 | Validity: cal_iso coverage within [0.94,0.96] for n>=500 | G1 n>=500 | >=90% of cells within the band; every violating cell is listed | y |
| H6 | Cross-fitting is needed: in-sample isotonic undercovers more than cross-fitted | G1 n in {50,100,200}, synthetic | coverage(insample) < coverage(cal_iso) - 0.01 in >=50% of cells | y |
| H7 | Gain scales with w=N/(N+n): at fixed n the oracle gain is monotone increasing in N and ~0 for N<<n | G2 | descriptive vs r*; same rule as H1 | y |
| H8 | Under 2013->2014 shift all methods (incl. ours) lose validity | G3 | coverage of every method <0.5 at n=2000 | y |
Gain claims are made only for the cells where the rule holds; failed hypotheses are reported as failed.
A cell is flagged "under-covering" if the upper Wilson bound of its coverage is < 0.95.

## Threat check
- Scope of filters: n<=P/4 filter applies only to populations whose size limits i.i.d. resampling (forest, ballots); all other sources
  use the full list of records; no records are dropped.
- Units/scale: calibrators are fitted on f and y on the same scale as used for evaluation; the distortions are defined on the raw
  f (probabilities clipped to [1e-6,1-1e-6] before logit; z-score for exp). No parameter transferred between datasets.
- Censoring/resolution: not a time-to-event study; MC resolution 0.31 pts coverage, widths reported to 3 digits.
- Selection confounds: calibrator type and K, B, strata fixed here, before outcomes; no tuning on evaluation data. Sources of
  type S-trained/S-distorted were chosen after seeing the profile (disclosed above); S-trained constructions (threshold
  75th pct, class_weight='balanced', latitude<35, red->white wine) were fixed before any interval was computed.
- Replication: random components = labeled draw, unlabeled draw, fold permutation, Y draw (synthetic); the new seed per rep
  re-randomises all of them. The population itself (the real dataset) and trained predictors are NOT re-randomised: claims
  about generalisation across datasets rest on the list of 20+ sources, not on replicates.
- Exact identities: cal_lin vs ppipp are equal in population (both linear); only cross-fit noise differs — used as a code sanity
  check, not as a finding. ppi/ppipp/classical equal ppi-python (checked).
- Power: see above. Limitation: with-replacement resampling from a finite dataset treats it as the true distribution.

## Compute plan
~0.08 s/rep (all 11 methods), G1 ~150 cells x 5000 reps ~ 1.7 CPU-hours => ~5 min on 32 workers; G2 and G3 smaller. One job
(`code/run_main.py`) with a dynamic task queue (imap_unordered, longest first, chunks of 50 reps, resumable by chunk files).

## RULE_CHANGES / deviations log
1. (06:55 UTC, after ~10 min of G1 had run; killed and ALL raw output deleted, G1-G3 relaunched from scratch)
   Old: strat5 = per-stratum PPI with strata and proportions from the pooled L+U predictions, variance sum_b pi_b^2[Var_Lb(Y-f)/n_b + Var_Ub(f)/N_b].
   New: strata and proportions from the unlabeled set; theta = mean_U(f)+sum_b pi_b mean_Lb(Y-f); var = Var_U(f)/N + sum_b pi_b^2 Var_Lb(Y-f)/n_b.
   Why: partial aggregate for alphafold n=2000 showed strat5 coverage 0.89 with width 0.84 x PPI++ (contradicting the
   efficiency argument); MC check showed the old se was 16% too small (it dropped the between-strata variance of pooled
   proportions). This is a bug fix in a *baseline*; no decision rule of H1-H8 was changed. No result produced with v1 is used.
   The check script is /tmp-only; the fixed version was verified by MC (coverage .948/.923/.955 on alphafold n=2000,100 and galaxies@oc3 n=500, 2000 reps).
2. Compute: the container quota is 4 CPUs (cgroup cpu.max=400000/100000), not 40; plan time estimate rewritten below.
3. (07:20 UTC, while G1-G3 run; neither G4 nor G6 has been run in full.) Additions, no change to H1-H8:
   - G5 (calibrators that also see X) is DROPPED as a simulation: `code/profile_fx.py` (population, 5-fold cross-validated GBM on 60k records)
     shows R^2(f,X) - R^2(f) <= 0.0005 for all three census sets, so the achievable gain from X given f is ~0 (stated in the paper as a population-level check, not as an interval experiment).
   - G4: actual ballots data (`code/run_g4_ballots.py`), widths only; strat5 is undefined for the binary predictor (degenerate strata) and reported as NaN.
   - G6 (descriptive sensitivity, no decision rule): cal_iso with K in {2,5,10,20} on synB_b2, synG_c1, galaxies@oc3, gene_expression@exp, housing_bal,
     galaxies; n in {100,500}; N=5000; R=2000 (`code/run_g6_folds.py`). K=10 remains the primary setting; it is fixed here before G6 outcomes exist.

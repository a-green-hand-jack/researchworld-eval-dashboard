# E0 — do the re-implemented estimators match the library?

`validate_kernel_*.json` (`code/scripts/validate_shap.py`): for each real model (fitted on the split of model seed 0), 20 explained instances, R=20 runs per
instance and budget B (nsamples): our `kernel` design vs `shap.KernelExplainer(l1_reg=False)` on the *same* model and background.  Reported per budget:
`rel_err_*` = mean over instances of (mean over runs of ‖φ̂−φ‖/‖φ‖); `run_sd_*` = mean over instances of the across-run sd of φ̂ (per feature, relative to ‖φ‖);
`paired_diff_err` = mean over instances of (lib − own error), `paired_diff_se` its standard error over the 20 instances (instances are the independent units).
`treeshap_maxabs_diff_vs_enumeration` = max |shap.TreeExplainer(interventional) − exact enumeration| over the 20 instances and all features.

`validate_perm_*.json` (`code/scripts/validate_perm.py`): same for our antithetic permutation estimator vs `shap.PermutationExplainer`, at equal number of
permutations P (shap `max_evals = P·(2d+1)`; each permutation evaluated forward and backward in both implementations); keys `P2,P4,P8`.

Notes: the library's randomness is `np.random.seed(1000·i+r)`, ours `default_rng([99,B,i,r])`, so the two samples are independent draws from (supposedly) the same distribution.
Exact enumeration is validated against TreeSHAP in margin (log-odds) space for XGBoost on Pima: max abs difference 4.9e-7 (check not stored as a file; script in this
README's history: `code/scripts/validate_shap.py` evaluated on the probability scale differs by 0.063 because shap's `model_output="probability"` rescales log-odds attributions — an
approximation in the library, not in our enumeration).  For random forest the difference is 0.0023 (max over 20 instances; max |φ| = 0.28), and shap's own attributions do not
sum exactly to f(x)−E f (additivity gap up to 0.0073); we have not traced the cause.

## Result of E0 (model seed 0; Pima and ACS-Income; 20 instances, R=20 runs; rf, xgb, lr, mlp)
* `validate_kernel_{pima,acs_income}_s0.json` (24 model×budget cells, B=50/100/200): the ratio of our mean error to shap's lies between 0.965 and 1.047; the paired difference (lib − own error) is within ±1.5 standard errors in 21 of 24 cells.  The one cell beyond 2 SE is lr, ACS-Income, B=50 (t=−2.3, our error 4.7% *higher*); at ACS-Income B=50 our error is higher than shap's for all four models (3.1–4.7%, t between −1.3 and −2.3), a small, consistent excess not seen at B=100/200.  Across-run sd also agrees (see `run_sd_*`).
* `validate_perm_{pima,acs_income}_s0.json` (24 cells, P=2/4/8): error ratio 0.953–1.044; |t| ≤ 1.5 in 23 of 24 cells, the exception being xgb ACS-Income P=2 (t=2.7, our error 5% *lower*).  With 48 comparisons one or two |t|>2 are expected under no difference; the only systematic pattern is the ACS-Income kernel B=50 excess above.
* So the re-implemented estimators reproduce the library's error and run-to-run spread to within about 5% at these budgets; the conclusions of the study are not an artefact of our re-implementation at that tolerance.  Only budgets ≥ 50 were compared (m=20 is outside what shap's KernelExplainer samples on d=8/10 in the same way; the minimum-norm fix only affects that regime).
* `treeshap_maxabs_diff_vs_enumeration` for xgb is 0.044 (ACS-Income) and 0.063 (Pima) on the probability scale: see the note above (shap rescales log-odds attributions to probabilities); it is not an error of the enumeration.
* Computed on: model seed 0 only, N=20 instances, not the full 150; this is a check of the implementations, not a result of the study.

## E0 at d = 16 and d = 20, m = 500 and 2000 (model seed 0; ACS-Employment and German; added after review)
`validate_kernel_{acs_employment,german}_s0.json` (same script, `--budgets 500 2000`; 20 explained instances, R=20 runs, rf/xgb/lr/mlp; background 50 (ACS-Employment) and 30 (German) rows as in E1).
`treeshap_maxabs_diff_vs_enumeration` is 2e-9 (rf) and 4e-9 (rf, ACS-Employment) on the probability scale; for xgb it is 0.024 (German) and 0.042 (ACS-Employment): the same shap probability-rescaling effect as above, not an enumeration error.
* 16 model×budget cells: the ratio of our mean error to shap's lies between 0.949 and 1.056 (run-to-run sd ratio 0.945–1.05).
* Paired difference (lib − own) within ±2 SE in 13 of 16 cells; beyond: German rf B=2000 (t = −3.65, our error 5.6% *higher*), ACS-Employment xgb B=500 (t = +2.24, ours 5.1% lower), and German mlp B=2000 (t = +1.76, within 2 SE, ours 2% higher). Of 16 comparisons one |t|>3 is not expected under no difference, but the size is 5.6%; there is no consistent direction across the other cells.
* So at d = 16 and 20 and m = 500, 2000 the re-implemented kernel estimator reproduces shap's error and run-to-run spread to within about 6%, the same tolerance as at d = 8, 10. Model seed 0 only, 20 instances; a check of the implementation, not a result of the study.

# Result-data contract requested from experiment-repo

Long-format CSV (or parquet), one row per (source, condition, selector, predictor, k, fold/test-unit
aggregate), each file with a `README`/header naming the generating script, seeds, commit, and data versions.
Columns marked * are what the figures cannot do without.

* **errcurve**: source{ollb1,mteb}, condition{ifam_lfo, iid, temporal, topq, ...}, selector, predictor, k*, metric{std_rmse, raw_rmse, agg_err}, value*, ci_lo*, ci_hi*, n_test_models*, n_draws (random selector), |C|, |T|.
* **reference**: per source/condition: full-information (all of C) error with CI; measured sampling floor (OLLB-v1 only) with CI; fitted unique-variance floor.
* **kstar**: source, condition, delta in {.05,.1,.25}, kstar, ci_lo, ci_hi, kstar_over_C.
* **paired**: selector_a, selector_b, predictor, k, mean difference, ci_lo, ci_hi, multiplicity method, adjusted flag.
* **conditions**: one row per row of table T1 with std_rmse, kstar(0.1) + CIs, and an `optimistic_reference` flag.
* **synthetic**: (r, coherence, d_j, M, k, predicted MSE from T1, empirical MSE, n reps) and fitted exponents with CIs.
* **calibration**: nominal level, empirical coverage + CI, by condition and k; interval score; ordering accuracy by k.

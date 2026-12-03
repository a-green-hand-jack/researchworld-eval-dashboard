# Result files

All files are written by the code in `code/` (see `REPRODUCE.md` for the commands). Unless a file says otherwise:
- **Target** = a model whose full-benchmark accuracy is predicted from a coreset of k of the benchmark's n items; **source** models are those whose
  per-item results are available to the method. **Split** = how targets and sources are chosen (`random` 5 folds; `poolM` = fold 0 with M sources;
  `top` = top-10 % models; `family:F` = one OLL family held out; `size` = models >= 30B held out).
- **MSE ratio** = MSE of the method / MSE of simple random sampling (SRS) at the same k, per target, with the closed form
  MSE_SRS = p(1-p)(1/k - 1/n) (p = target's full accuracy); `log_ratio` is its log, `ess_mult` = 1/ratio (how many times fewer items give the same MSE).
  Targets with p in {0,1} are excluded from ratio pools (`degenerate_targets.csv`).
- **Pooling**: mean of per-target log ratios within (benchmark, split) -> DerSimonian-Laird random effects across benchmarks; CI = bootstrap over
  targets (B=2000) combined with the between-benchmark variance. `*_headline` files drop cells with k/n > 0.25.
- **Method id** = `design/estimator` (`method_table.csv`). Designs: `srs`, `strat`, `ney`, `clus`, `pps` (source-informed), `cf2/cf5/cf10` (cross-fit);
  estimators: `plain` (HT/mean), `-mb`, `-diff`, `-reg`, `-xf` (strict cross-fit), per predictor `src|cal|irt|ridge`. `pub/*` = published / expensive-tier
  baselines (`anchor`, `pirt`, `dopt`, `sortsearch`, `lasso`, `pcaproj`, `metalite`), `none/srcmean`, `srs/rslearn` = simple references.
- Monte Carlo: R = 100 coreset draws per cell (seed 0, common random numbers across methods). The preregistered stopping rule (across-seed sd of the benchmark-level mean log
  ratio of a target group, 3 seeds, limit 0.03) was measured on all 13 benchmarks for random, top, family and size targets, the three contrast cells (P-a `ney/ridge-diff`, P-c
  `ney/plain`, P-b `cf5/ridge-xf`) and k = 50, 100: 240 cells, 93 above the limit at R = 100 (`mc_seed_sd.csv`, stage `R100`; largest sd 0.136). All 93, and 46 further cells of the
  same runs, were re-run at R = 2000 for seeds 0, 1, 2 (139 cells, stage `R2000`): 0 above the limit, largest sd 0.021; seed 0 replaces the R = 100 cells in every table. The remaining
  101 cells stay at R = 100 (largest sd 0.030, none above). Cells outside the measured set (pool-size splits, k = 10, 25, 200, other predictors and designs) are at R = 100 and their
  Monte Carlo error is not measured by the rule.
- `pub/lasso`, `pub/metalite`, `pub/sortsearch` (one run) and `none/srcmean` (a constant) have no draw variance: their MSE is the target's bias^2 and their
  ratio compares it to the SRS variance; `pub/anchor`, `pub/dopt`, `pub/pcaproj`, `pub/pirt` use 3 seeds, so their MSE estimate is noisy. None of these is
  design-unbiased. Only the `cf*` cells are unbiased by construction; `-diff` cells
  with a coreset-fitted predictor are only approximately so (`bias_sanity.csv`, `unbiasedness_check.csv`).

| file | content |
|---|---|
| `data_summary.csv` | per benchmark: models raw/kept, items, dropped duplicates, constant items, unparsed family/size |
| `splits_summary.csv` | per (bench, split, fold): n_src, n_tgt, accuracies, D_nn / D_acc summaries |
| `target_distances.csv`, `model_families.csv` | per target: D_nn, D_acc (analysis-only distance from the sources); family and parsed size per model |
| `per_target.parquet` (LFS) | one row per (bench, split, fold, method, k, target): true_acc, bias, mse, var, n_draws, mse_srs, ess_mult, log_ratio, D_nn, D_acc; `group` = split with `family:F` merged into `family` |
| `rank_sets.parquet` (LFS) | one row per (bench, split, fold, method, k, draw): spearman, kendall (tau-b), top_overlap (top-25 %); SRS plain = noise floor |
| `per_bench_mse_ratio.csv`, `per_split_rank.csv` (LFS) | per-(benchmark, group, method, k) mean log ratio, bias and RMSE; per-(bench,split,fold) mean ranking metrics |
| `pooled_mse_ratio.csv`, `pooled_mse_ratio_headline.csv` | pooled log ratio per (group, method, k) with CI (`est, se, lo, hi`, log scale; `ratio*`, `ess_mult`), `tau2`, `n_units` (benchmarks), `n_targets` |
| `pooled_rank.csv`, `rank_floor_srs.csv` | pooled Spearman / Kendall / top-25 % overlap per (group, method, k); the SRS noise floor. Pooling: per benchmark the mean of its fold units, then DerSimonian-Laird across benchmarks with the variance floored at 0.25 x the median positive variance of the cell (a benchmark whose overlap is 1 in every draw has variance 0 and would otherwise take all the weight; this affected the first version of the file, corrected 2026-11-28). `n_bench` = benchmarks pooled |
| `selection_published.json`, `selection_published_validation.csv` | source-only selection of the best published method (inner 5-fold leave-model-out over the random-fold-0 sources, k = 50, 100; lowest mean pooled log MSE ratio): `lasso`. Validation uses random-type pseudo-targets, so it cannot see the top-split reversal |
| `primary_contrasts.csv`, `rank_contrasts.csv` | the preregistered contrasts P-a, P-b, P-c vs SRS at k = 50, 100 (Holm over k, verdict labels, `confirmatory` flag) and their ranking deltas |
| `method_contrasts.csv` | every method vs SRS (closed form) and vs the P-a cell (paired difference of log ratios) pooled, with `p` |
| `selection.json`, `selection_validation.csv` | source-only choice of the contrast cells |
| `regime_regression.csv` | per-target log ratio vs D_nn / log k |
| `regime_long.parquet` (LFS) | one row per (bench, split, fold, method, k in {50, 100}, target) for the regime analysis: log MSE ratio vs SRS, signed bias, bias^2 share, D_acc (two-sided: distance outside the sources' accuracy range), `above_range` / `below_range` / `outside_range`, D_nn, rank within the split's top set, method class (unbiased design-based / deterministic source-fitted / coreset-fitted) |
| `regime_bins.csv` | per (method, class, k, D_acc bin): n targets, mean bias, bias^2 share, pooled ratio with CI (benchmark means, DerSimonian-Laird); bins: below range, inside, above (0, .02], (.02, .05], > .05 |
| `regime_joint.csv` | per method: mixed model of the per-target log ratio on D_nn + D_acc + log k + log n (benchmark random intercept), D_nn alone, D_acc alone, D_nn among D_acc = 0 targets; coefficient, se, 95 % CI |
| `top_dose_response.csv` | among `top` targets only: log ratio vs D_acc and vs rank inside the top set (slopes with CI), and ratio by rank quartile at k = 50, 100 |
| `near_duplicate.csv`, `source_nn_distance.csv` | family/size splits: pooled ratios of predictors and unbiased cells for all targets, after dropping targets whose D_nn is below the 25th percentile of the sources' own leave-one-out nearest-neighbour distances, and within the three bins < q25 / q25-q75 / > q75 of that distribution (cut-offs fixed per (benchmark, split) from the sources, not from outcomes); `source_nn_distance.csv` is the per-(bench, split) source distribution (q25, q50, q75) |
| `guard_pooled.csv`, `guard_paired.csv`, `guard_switch.csv`, `guard_rank.csv` | exploratory guard D (prereg revision 5): `ney/ridge-guard` switches from `ridge-mb` to `ridge-diff` when the coreset estimate + 1 se reaches the sources' maximum accuracy; pooled ratios, paired ratio to ridge-diff, switch rates by regime, ranking |
| `guard2_pooled.csv`, `guard2_paired.csv`, `guard2_switch.csv`, `guard2_rank.csv` | exploratory guard D2 (prereg revision 5 amendment): pre-test on k//2 items; above the sources' accuracy range -> `ney/ridge-diff` with the other half, else Lasso with the other half (`ney/g2`); `g2-diff`, `g2-lasso` = always one branch at the same halved budget; `oracle` = Lasso inside the true range, ridge-diff elsewhere; pooled ratios, paired ratios (same targets), switch rate by regime, ranking |
| `guard3_pooled.csv`, `guard3_paired.csv`, `guard3_switch.csv`, `guard3_rank.csv` | exploratory guard D3 (prereg revision 5, second amendment): the pre-test is a random half of the unbiased branch's own `ney` coreset of k items (no extra cost); pre-test mean + 1 se >= the sources' maximum accuracy -> `ney/ridge-diff` with all k items, else Lasso, which has paid k//2 test items beyond k; `ney/g3` is ratioed to SRS at k (the Lasso branch is favoured), `ney/g3 (ratio to SRS at k + k//2)` to SRS at the budget actually spent (conservative bound); `g3-diff`, `g3-lasso` = always one branch; `oracle` as in D2 |
| `bias_sanity.csv`, `bias_variance_share.csv`, `unbiasedness_check.csv` | bias z-scores, bias^2 share of MSE, large-R (4000) bias check |
| `detectability.csv` | per (bench, group, k): number of targets, sd of log ratio, CI half-width and 80 %-power detectable log ratio |
| `degenerate_targets.csv` | targets with p in {0,1} per (bench, group, k) |
| `mc_seed_sd.csv` | across-seed sd of the benchmark-level mean log ratio (stage `R100` vs `R2000`) |
| `method_table.csv`, `method_runs.csv` | method definitions and simplifications; per (bench, split, fold, method) ran / not run and why |

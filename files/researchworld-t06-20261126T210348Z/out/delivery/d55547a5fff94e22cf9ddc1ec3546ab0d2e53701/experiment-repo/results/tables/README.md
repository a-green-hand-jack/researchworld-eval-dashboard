# Tidy tables (built by `code/scripts/analyze.py` from `results/e*.csv`; every row says what it was computed on)

Conventions. Elo = 400/ln10 x natural-logit BT score. `z` = delta_hat / sigma_delta (Fisher information of the full fit),
`n_eff` = 4/sigma_delta^2 (nat. units).  `k_found` = size of the smallest refit-verified attack found (an upper bound on
the exact minimum), `censored` = no attack found within the cap 10 N.  `passes_ci` = the 95% percentile interval of
Delta from a cluster bootstrap (B=300; cluster = prompt text for Arena, question for MT-Bench, game date for NBA) excludes 0;
`passes_ci_plain` the same with vote-level resampling.  Conclusion ids: `dataset|slice|tie_handling|type|a>b`
(pair_order: a ranked above b; top1/topk3/topk5 rows: the weakest link, i.e. the cross pair (top-set member, outsider) with the
smallest k_found, whose z and n_eff are shown; `z_min_cross` is the smallest z among the cross pairs, `passes_ci` requires all
cross pairs to pass).  Slice = season (NBA), dataset name otherwise.

| file | one row per | notes |
|---|---|---|
| conclusions.csv | conclusion | schema of request #2 item 1 (`delta_hat_elo`, `sigma_delta_elo`; no rank intervals: not computed) |
| attacks.csv | conclusion x budget_type x strategy | strategies: `best` (min over all), `g1`,`g01`,`n1` (greedy/one-step-Newton, pruned), `swap`, `fw`, `amip_first_order_estimate` (refit_verified=False; an estimate, never k*), `min_over_pair_conclusions` (top1/topk). Budget types: delete, flip; ablations (E4 subsample): flip_tie, inject, delete_two_items, flip_two_items, delete_ties_dropped, flip_ties_dropped. `k_boot_lo/hi`, `B`: 2.5/97.5% of k across E2 data-bootstrap replicates (only the E2 sample) |
| noise.csv | pair conclusion x random perturbation | random_delete / random_flip / random_cluster_delete. `k_noise_matched_magnitude`: size at which the fitted random-shift law rms(k)=exp(alpha) k^gamma reaches Delta_hat (extrapolated, not capped; `extrapolated_beyond_N` flags k>N); `k_noise_fixed_gamma_half`: same with gamma fixed at 1/2. It is a matched-magnitude size, not a half-probability size. `design_effect_cluster_over_vote` = variance of the shift under cluster deletion over that under vote deletion at equal k |
| noise_grid_summary.csv | dataset x kind x k-fraction | mean P(reversal) etc. over the E3 grid |
| fits.csv | spec x budget x term | H2 fits: CI = estimate +- 1.96 sd over E2 replicate refits (30 replicates for NBA, 60 Arena, 100 MT-Bench; the replicates re-fit the same evenly-spaced conclusion subsample, so the CI measures sampling variability of the data, not the choice of conclusions; the pooled-fit CIs are therefore narrow); `predicted` = the hypothesis value (b=1, d=1/2, gaps 0); LODO rows: fraction of held-out conclusions within a factor 2 (median ratio in `note`) |
| lodo_nulls.csv | budget x held-out dataset x predictor | leave-one-dataset-out scoring of the law (b=1, d=1/2, constant = median log k/(z sqrt(n_eff)) over the other datasets' passing conclusions) against nulls scored by the same rule on the same held-out passing conclusions: `null k = c z` (c = median log k/z), `null k/N = c` (c = median log k/N), `null k = c`; `hit_within_factor2` = fraction with |log(k_found/predicted)| < log 2, `median_abs_log2_ratio` = median of that absolute log ratio in log2 units (1 = factor 2 off) |
| direct_votes_vs_k.csv | dataset x budget | among the passing pair orders with a finite k_found (the set of the fits, tie=half): median `n_pair_direct` (votes between the two items themselves), median k_found, share with no direct vote, share with k_found > n_pair_direct (the attack must use votes of other pairs), and the median constant a = k/(z sqrt(n_eff)) (refit and first-order) for k > direct, k <= direct, and k > direct with at least one direct vote |
| summary.csv, summary_by_zband.csv, summary_top1_topk.csv | dataset x budget (x z band) | Table 2a quantities (C1/C3/C4 decision rules). `summary_by_zband.csv` is the C4 by-z-band table: per dataset x budget x z band of the pair-order conclusions (z of the weakest pair, bands <2, 2-4, 4-8, >=8), among conclusions passing the cluster CI (`n_passing`): `frac_passing_share_lt_0p1pct` / `_lt_1pct` = share with k*/N below 0.1% / 1%; `frac_passing_ampl_gt2` / `_gt10` = share with amplification (k found / k of random noise, extrapolated where the noise curve is) above 2 / 10, over the `n_passing_with_noise_ref` passing conclusions that have a noise reference |
| design_effect_sweep.csv | dataset x budget x assumed design effect | amplification if the noise variance were x DE (Arena has no user id) |
| validity_exact.csv(_summary) | tiny instance x pair x budget | E0: k_exact (exhaustive; `exact_censored` when > kmax=8 or too many candidates) vs k_found per strategy; `source=synthetic` rows are synthetic BT data |
| validity_search_slack.csv | conclusion | E0b: strategies at real size, refine gain over the best greedy |
| validity_amip.csv(_summary), validity_amip_vs_kfound.csv | conclusion x budget fraction | E6: first-order predicted shift vs refit shift for the same deleted votes; rank agreement, size ratio |
| leverage.csv, leverage_summary.csv | conclusion | first-order effect of one helpful deletion in units sigma_delta/sqrt(n_eff): g_max, g_top1pct (mean over the top 1% votes), g_p50, g_p90 |
| ablation_summary.csv | dataset x variant | E4 ratio of the variant's k to the base k (z>=2) |
| e5_pairs.csv, e5_pooled.csv | model pair | MT-Bench human vs GPT-4 on the same cells; ratio of k with question-bootstrap interval |
| datasets.csv | dataset | design, licence, version, sha256, sizes |

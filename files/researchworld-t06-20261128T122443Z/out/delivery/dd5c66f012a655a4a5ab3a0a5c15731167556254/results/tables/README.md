# Result tables for figures and tables (made by `scripts/build_tables.py`; one row per measurement)

Common to all: aggregator = Bradley-Terry maximum likelihood on class counts, ties as half a win for each side, ridge 1e-3 on item scores
(NBA: one home-advantage parameter, no ridge, regular season, one row per game). A conclusion is "a above b" for the pair of adjacent ranks
(r, r+1), r = 1..10 (F2); r = 1 is also F1; r in {3, 5, 10} is also the F3 boundary. `perturbation` = removal (delete votes) or flip (reverse decisive
votes; ties are never flipped). Every k* is an UPPER BOUND on the true flip budget (smallest refit-verified witness found); no lower bound is claimed.
**Censoring.** The search cap is every vote of the board (`cap_votes` = N). No conclusion in any table hit it (`censored` is false in every row), and
no budget exceeds the votes involving the pair (`kstar_over_Nab` < 1 everywhere). The cap was not fixed as a fraction before the runs (deviation 3 in `deviations.md`).

## results_main.csv
`kind`: `main` = full-data boards; `replicate_board` = NBA seasons and Arena chunks used as replicates for the design test (`split` = pilot or test).
`dataset` / `variant` / `board`:
- `Arena55k` / `human`: all 57,477 votes of Arena-55k (64 models, cluster = prompt). `human_sub`: the 49,938 battles that join by id to the LLM-judge files (the human side of the paired contrast).
- `Arena-judge` / `judge_<name>`: the same 49,938 battles with the verdict of one of 17 LLM judges (argmax of order-averaged probabilities; own ranking).
  `judge_<name>_humanpairs`: the same judge board, conclusions fixed to the human ranking's pairs; `agrees` = the judge orders the pair as the human does (if false the pair is oriented to the judge's winner).
- `MT-Bench` / `human` (3,355 expert votes), `gpt4_all` (2,400 GPT-4 verdicts on all its pairs), `human_matched` / `gpt4_matched` (the same 3,355 (question, turn, pair) items, GPT-4's verdict
  attached to every human vote; this is the identical-pair set: every human item has a GPT-4 verdict), `*_humanpairs` (conclusions fixed to the human ranking). Cluster = question; 6 models, so r <= 5 and F3 k in {3, 5}.
- `NBA` (board `nbaYYYY`, one season, cluster = calendar month), `ArenaM30` (board = 1,230-vote chunk among the half's 30 most frequent models, ranking re-estimated in the chunk; 14 per half), `ArenaB5` (one fifth of an Arena half, ~5.7k votes, all models).
  Pilot = NBA 1947-79 and Arena half A; test = NBA 1980-2015 and Arena half B (split seed 20261128). These boards have no random null and no stronger search (S3).
Columns: `N_board_votes`, `N_ab` (votes involving a or b), `gap` (theta_a - theta_b), `kstar_refit` (min of greedy S2 and stronger search S3 where S3 ran), `kstar_s2` (greedy with exact refit after every vote),
`kstar_s3` (greedy with 5-candidate exact lookahead, fixed-point, pruning, 20 noisy restarts: run on `main` boards for r in {1, 3, 5, 10} only; improved S2 in 2 of 44 searches), `kstar_amip` (first-order, integer),
`kstar_first_frac` (first-order, continuous), `witness_valid` (independent from-scratch refit), `kstar_over_Nab`, `kstar_over_N`,
`z_arena` (gap / SD of the gap over 300 Arena-style resamples of votes), `z_cluster` (same, resampling clusters), `sd_*`, `N_eff` (participation ratio of first-order influences, over the perturbation's votes),
`tau_first` = kstar_first_frac / (z_arena sqrt(N_eff)) (pre-registered primary tau), `tau_cluster`, `tau_ij` (z from the infinitesimal-jackknife SD), `tau_refit` = kstar_refit / (z_arena sqrt(N_eff)),
`reversal_freq_naive` = share of the 300 naive resamples with the pair reversed (fixed pair), `phi_neg_z` = Phi(-z_arena), `null_reverse_frac` (200 random removals/flips of exactly kstar_refit votes: share that reverse the pair),
`null_delta_med`.
CIs (rows with a bootstrap, `main` boards of human / gpt4_all / judge / matched variants): `k1_lo/hi` = 2.5/97.5 percentile of the first-order budget over 300 resamples, `log_tau_ij_lo/hi` likewise for log tau_ij;
**both are for the conclusion "rank r of the replicate's own ranking"**, not for the fixed pair. `kstar_lo/hi` (Arena-55k `human`, MT-Bench `human` and `gpt4_all`) = percentile of the refit-verified greedy witness over the same kind of resamples (B=300).
The witness CI is of S2 (not S3). Cluster-resampling CIs for k* were not computed.

## validity.csv
`source`: real board (rows of `main` boards), real small instance (random vote subsamples of Arena-55k / MT-Bench of 80-200 votes; exact minimum by enumeration where the witness <= 6), SYNTHETIC board (code check S-a; never a study result).
`k_amip_predicted` (first-order integer), `k_refit_verified` (min of the searches), `k_greedy`, `k_stronger_search` (blank where not run), `k_exact` (enumeration; blank otherwise), `instance_size` (votes).

## replicates.csv
`replicate_kind` = board (NBA season / Arena chunk; `log_tau` = log tau_first, removal or flip) or bootstrap draw (naive resample of a main board; `log_tau` = log tau_ij of the draw's rank-r conclusion; `log_kstar` = log first-order budget).
## design_test.csv
Pre-registered test (`results/prereg.md`): Arena-M30 minus NBA on the board-mean of log tau_first (removal, F2 r <= 10), test boards (14 vs 36), 95% percentile CI over boards (10,000 resamples within dataset);
margin 0.2 fixed in the commit given in `margin_recorded_in_commit` before the test run. Rows 2-4 are sensitivity analyses added after the pilot. The last row (MT-Bench) is a different quantity (tau_ij, one board, question-level bootstrap draws).
`board_summary.csv`: one row per replicate board. `covariate_adjustment.csv`: exploratory OLS with covariates (not pre-registered).
## paired.csv
Identical votes, two sources of verdicts: Arena human vs each of 17 judges (`judge_or_pair` = judge name), MT-Bench expert vs GPT-4 (`mtbench_human_vs_gpt4`). Conclusion = the human full-sample ranking's pair (r, r+1), oriented on each side and replicate so that its gap is >= 0.
First-order budgets (removal / flip); z is the infinitesimal-jackknife z (gap / SD_IJ) so that every term is defined per replicate and log_k = log_tau + log_z + half_log_neff holds exactly per replicate.
`delta_*` = judge minus human; `_lo/_hi` = 2.5/97.5 percentile of the paired difference over vote-level bootstrap replicates (same resampled votes on both sides; 1000 for Arena judges, 500 for MT-Bench). `judge_orders_pair_as_human` is the full-sample orientation flag.
## bootstrap_sd.csv, datasets.csv, additions.csv
`bootstrap_sd.csv`: SD of the gap, Arena-style vs cluster resampling (300 each), per conclusion; `cluster_unit` per dataset. `datasets.csv`: Table 1 facts computed from the raw files. `additions.csv`: addition budgets
(votes added; offline, any outcome on any pair seen in the logs; refit-verified greedy witness) next to the removal budget of the same conclusion, tier 2 (`k_add`, `k_rem`, `k_add_over_na`).
## paired_summary.csv, paired_disagreements.csv
`paired_summary.csv`: per dataset and perturbation. For each judge (MT-Bench: the one pair) the paired differences (judge minus human) of log k, log z, half log N_eff and log tau are averaged (mean) over the conclusions r on which the judge orders the human pair as the human does; the columns give the median / min / max / count over judges of those per-judge means. Within a judge the terms add exactly (log k = log z + half log N_eff + log tau); medians across judges need not add exactly.
`paired_disagreements.csv`: per judge, how many of the human ranking's adjacent pairs (r <= 10; MT-Bench r <= 5) the judge orders the other way (left out of `paired_summary.csv`, flagged in `paired.csv`).
## aggregators.csv
Q5, tier 2 (`q5_*.csv`): conclusions = adjacent pairs (r, r+1), r <= 10 (MT-Bench r <= 5), of the aggregator's OWN full-sample ranking (`aggregator` = davidson | winrate; `same_pair_as_bt` = the pair equals the BT pair of that rank). Arena-55k and MT-Bench human boards only.
`z_naive` = gap / SD over 200 naive resamples; `k1_*` first-order, `kfrac_*` continuous first-order, `neff_*`, `k_s2_*` the greedy refit-verified witness (upper bound; no S3), `tau_naive_*` = kfrac / (z sqrt N_eff), `tau_refit_*` = k_s2 / (z sqrt N_eff); `_rem` removal, `_flip` flip.
Davidson gap = difference of the item parameters; win-rate gap = difference of win-rate scores. The win-rate witness changes only votes that involve one of the pair's two items (the only votes that move the gap).

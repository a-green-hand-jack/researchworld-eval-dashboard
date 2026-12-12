# results/ schema

All files are long-format Parquet (one row per replication or per protocol per replication) unless stated. Intervals are
always given in two kinds: `*_mc_*` = split-to-split Monte-Carlo interval (replications of the random search/report split,
pool fixed) and `*_pool_*` = pool-level interval (bootstrap of the question pool, or, for the synthetic arm with several pool
seeds, the across-seed t interval). `manifest.csv` lists each file with script, seed, rows and a `partial` flag.

## `<stem>_cells.parquet`
`id, gen, n, K, proc, params (JSON), protocols` -- one row per grid cell. `gen` = candidate generator (`S` synthetic;
`Ti, Tf, P, D` real); `n` = search-set size; `K` = nominal number of configs evaluated; `proc` in {rs, sh, greedy}.

## `<stem>_reps.parquet` (one row per replication)
`cell_id, rep, kind` (`mc` or `boot`), `delta` = reported (R0) minus fresh accuracy of the selected config, `reported`,
`fresh` (accuracy of the selected config on the truth block = pool minus search set minus reservoir), `sel`, `rounds`, `K_eff`
(effective number of independent configs), `sn` (spread/noise ratio), `leak` (measured leakage of the reported number).
`kind=boot` rows hold, per bootstrap pool, the mean `delta` over `--boot-reps` replications and `delta_var_within`.

## `<stem>_protocols.parquet` (one row per protocol per replication)
`cell_id, rep, protocol, est, lo, hi, target, delivered, kind, boot`. `est`/`lo`/`hi` = the number and 95% interval the
protocol reports; `target` = fresh accuracy of the config the protocol delivers (`delivered`; Tier A protocols deliver the
selected config, R2/R2' the config selected on the search half, R3 the config selected on the full set). Error of the reported number
= `est - target`; coverage = `lo <= target <= hi`. `kind=boot` rows are protocol runs inside pool-bootstrap replications (`boot` = pool index).

## `tables/<tag>_delta.csv`, `tables/<tag>_protocols.csv`
Per cell (and protocol): `delta_mean, delta_split_sd, delta_mc_lo/hi, delta_pool_lo/hi, delta_pool_sd`;
`coverage, cov_mc_lo/hi` (Wilson), `cov_pool_lo/hi`; and, each with both interval kinds (`*_mc_lo/hi` = normal interval over replications, `*_pool_lo/hi` = across pool seeds t interval, or pool bootstrap with within-pool noise removed, NaN where not distinguishable from noise): `bias` (mean of reported minus target), `rmse` (square root of the mean squared error; intervals are those of the mean squared error, square-rooted), `fresh_delivered` (= fresh accuracy of the delivered config, Tier B pair with `bias`), `est_mean` (mean reported estimate `est`); plus `err_sd, width` (point values).

## `tables/<tag>_fits.csv` (E2, `src/fits.py`)
One row per (tag, tau, gen, proc, params, K) with >= 3 values of n whose mean Delta is positive: `slope` = OLS slope of log(mean Delta) on log n over `n_min..n_max`
(`n_points` values, `r2`). `slope_mc_lo/hi` = bootstrap (400) of the replications within each n cell; `slope_pool_lo/hi/sd` = pool-level interval of the
slope, `pool_kind` says which (`across_<k>_pool_seeds_t`, or `pool_bootstrap_B<B>_unpaired`: unpaired draws across n, so conservative; empty with `slope_pool_sd_ub`
when between-pool variance is not distinguishable from replication noise). `delta_positive_at_every_n` = the MC lower bound of the mean Delta is > 0 at every n
(false for K=1 null cells; their slope is not interpretable). A slope is a fit over the stated n range only.

## `tables/<tag>_decompose.csv` (E3, `src/decompose.py`)
One row per (tag, tau, gen, proc, params, n, K): `leakage` (mean measured leakage of the reported number), `selection` (mean of Delta - leak of random search at the same
gen/n/K), `adaptivity` (mean of Delta - leak of the proc minus that of random search; 0 for rs), `total` (= their sum = mean Delta of the proc), each with `_mc_lo/hi`
(selection, adaptivity) and `_pool_lo/hi` (across pool seeds, or unpaired pool bootstrap for a single pool). `has_reference_rs` is false if no rs cell of the same
gen/n/K exists (then selection/adaptivity are NaN). K=1 rs rows are the selection-free cells: selection ~ 0, leakage = the leakage-only optimism.

## `tables/e6_*.csv` (E6, `src/e6_summary.py` on `e6/e6_synth_tau<tau>_s<pool seed>.parquet`)
`e6_lift.csv` P(claim 'tuned beats untuned') by true-lift bin (`le0` = false-claim rate), rule, n, K; `e6_ab.csv` same for A-vs-B by true-difference bin (n, KA, KB, shared);
`e6_budget.csv` reported vs fresh value of the best-so-far config by budget; `e6_rank.csv` Kendall tau between reported and fresh ranking by spread of log K or log n.
All with `_mc_*` (Wilson/normal over replications) and `_pool_*` (t over pool seeds) intervals. Synthetic arm only (labelled in the file name).

## `manifest.csv`, `compute.csv`
`manifest.csv`: `file, truth, kind (raw|table), script, arm (synthetic|real), tau, pool_seed, rows, status (final|interim)`. `truth` (real-arm files) = the truth definition of the file (below). `status=interim` marks files that will be
regenerated; none is interim now (the real matrix is complete). Raw run files are delivered compacted under `cases/` (float32); the synthetic `*_protocols.parquet` and the real fixed-block (`realtb_*`) `*_protocols.parquet` are not delivered (venue size limit) and are regenerated by the same `run_grid.py` command (README), the tables computed from them are delivered. `compute.csv`: `job, note, cpu_hours, wall_s` per finished job (headline-number provenance).

## `tables/live_seeds.csv`, `tables/live_summary.csv` (E9, `src/live_summary.py` on `results/real/live/*.json`)
Live greedy optimizer on the real arm (`src/live_opt.py`, own MIPRO-style loop, K=10 proposals in 3 rounds, n in {60,120}, seeds 0-9, all 20 runs complete, `partial=False`).
`live_seeds.csv`: one row per (n, seed): `reported_R0` (search-set accuracy of the delivered config), `reported_R1` (excluding the config's demo questions),
`fresh` (accuracy of the delivered config on the fixed 300-question truth block, disjoint from the search set), `delta = reported_R0 - fresh`, `leak`, `base_reported`
(search-set accuracy of the untuned baseline instruction), `base_fresh` (its accuracy on the truth block, one evaluation, `src/live_base.py`), `reported_gain = reported_R0 - base_reported`,
`fresh_gain = fresh - base_fresh`. `live_summary.csv`: per (n, quantity) mean over the 10 seeds, `t_lo/hi` (t interval over seeds), `boot_lo/hi` (bootstrap over seeds), `truth_block_se`
(binomial SE of one accuracy on the 300-question truth block). The intervals are over seeds (search-set draw and proposal randomness) at one pool and one truth block; the truth-block
sampling noise is NOT in them. In particular every `fresh_gain` shares the single baseline evaluation (0.333 on the truth block, SE 0.027), so the fresh-gain intervals are conditional on it;
the baseline's accuracy on the truth block is above the ~0.30 typical of the real configs, so the sign of `fresh_gain` is a statement about this truth block, not a pool-level result.

## `tables/live_paired.csv` (E9, `src/live_paired.py` on `results/real/live/*.json` and the truth-block correctness vectors of `src/live_tbvec.py`)
Paired intervals for the live arm that DO include the truth-block sampling noise (which `live_summary.csv` does not). `live_tbvec.py` rescored the delivered config of each of the 20 live runs, and the untuned baseline instruction (`base`),
on the 300-question truth block, keeping the per-question correctness (delivered: `results/real/live_tbvec/<tag>.npy`, 300 values in {0,1}; `base.npy` = the baseline) (the mean is asserted equal to the recorded `fresh`). Per (n, quantity), quantity in `reported_gain` (reported - base_reported), `fresh_gain` (fresh - base_fresh),
`excess = reported_gain - fresh_gain`, `delta = reported - fresh`: `mean`, `sd_over_seeds`, `t_lo/hi` (t interval over the 10 seeds; truth block fixed), `boot_lo/hi` (two-way bootstrap: seeds and truth-block questions resampled together, the baseline
vector resampled with the same questions, so the shared baseline evaluation is paired with the runs), `n_seeds`, `truth_questions`, `baseline_fresh`. The pool (1000 questions) and the search-set draws' pool are fixed: no pool-level interval.

## `tables/real_gain_comp.csv`, `tables/real_gain_tb.csv`, `cases/real_gain_{comp,tb}_{cells,reps}.parquet` (gain of the selected configuration over the untuned reference Z0, real replay; `src/gain_summary.py`)
Per (gen, proc, params, n, K), one row; random search / successive halving / greedy (default params), 1000 NEW replications per cell (new draws: no protocols are computed, so `delta` agrees with `real_*_delta.csv` only up to Monte-Carlo noise) and 100 paired pool resamples x 100 replications. `_comp`: truth = pool - S - reservoir (complement); `_tb`: truth = the fixed 300-question block (search sets drawn outside it), the same block as E6 and the live arm.
Per replication: `reported_gain = a_S(selected) - a_S(Z0)` on the same search questions S; `fresh_gain = a_T(selected) - a_T(Z0)` on the same truth questions T; `excess = reported_gain - fresh_gain = Delta(selected) - Delta(Z0)`. Each has `mean`, `_mc_lo/hi` (normal interval over the replications; one fixed pool), `_pool_lo/hi` (pool bootstrap, within-pool noise removed; empty = between-pool variance not resolved) and `_pool_sd_ub`.
`p_fresh_gain_pos` = share of replications with `fresh_gain > 0` (+ Wilson `_lo/_hi`). `delta, reported, fresh, z_reported, z_fresh` = means of the components. D: Z0 is the untuned instruction; the D configs contain demonstrations from the reservoir, which is inside S (so `reported_gain` of D contains the reservoir offset, see `real_reservoir_offset.csv`) and never in T.
The pool interval of `fresh_gain` is the uncertainty about whether the family's configurations beat Z0 in the population of questions; it is wide because Z0's own accuracy moves with the pool. For `_tb` it also contains the block's idiosyncrasy relative to the pool.

## `tables/qaware_real.csv`, `tables/qaware_synth.csv`, `tables/real_qa_{delta,protocols}.csv`, `tables/synth_qa_{delta,protocols}.csv`, `cases/real_qa_{cells,reps}.parquet`, `cases/synth_qa_*` (question-aware proposer, `core.run_qaware`, `src/qaware_summary.py`)
Question-aware proposer (E5 mechanism (i), stronger test; stays inside the fixed candidate set): start from a random config; each round pick, among the unevaluated configs, the `B = ceil((K-1)/rounds)` with the highest correctness on the search questions the *incumbent* (best so far) got wrong, score them on the search set S, the best so far moves. Only S is used. `rounds` = 4 on the real matrix; 4, 16, 63 on the synthetic arm (the result does not depend on it).
One row per (gen, n, K) on the real matrix (complement truth; K in {4, 16}; K = 24 would evaluate the whole set and equal random search), per (n, rounds) in the synthetic arm (K = 64, tau 0.1, pool seeds 0-2, N=20000, C=200). Columns: `delta_rs`, `delta_qaware` (mean over replications of reported - fresh; real: 2000 rs and 1000 qaware replications; synthetic: 1000 per pool and cell, rs from `e4_tau0.1_s0..2`), `delta_greedy` (real only, `real_shg`), `qaware_minus_rs` = difference of the two means with `_mc_` interval (split-to-split, independent cells) and `_pool_` interval (real: PAIRED pool bootstrap, the rs and qaware boot runs use the same weights for pool b, within-pool noise removed, NaN where the between-pool variance of the difference is not above the noise; synthetic: t interval over the 3 pool seeds of the per-pool difference). `cov_<protocol>_<qaware|rs>` (+ Wilson `_mc_lo/_mc_hi`): coverage of the 95% interval of R0, R4a_optboot, R4b_eb, R2, R3 for the config each delivers, same quantity as `real_*_protocols.csv`.
`real_qa_*` / `synth_qa_*`: `summarize.py` outputs of the qaware runs (tags `real_qa`, `synth_qa`; the real protocol pool intervals use 100 paired pools x 100 replications, `run_grid.py --boot-paired --boot-protocols`, merged with `merge_shards.py --boot-protocols-from`). The raw protocol rows (29 MB real) are not delivered (size limit); the commands in `code/README.md` regenerate them.

## `tables/p3_anchor.csv` (`src/p3_anchor.py` on `results/real/pool_matrix.npz` and `configs/configs.json`)
phi, psi and an effective transfer measured on the cached real matrix, per generator and pair set (`all` ordered pairs of the 24 configs; `one_edit` pairs differing by exactly one edit: Ti one of role/task/output phrase, D one demo swapped; Tf and P have none).
Per random half-split (S, H; 200 splits): `phi_hat` = P(child right | parent wrong) on S, `psi_hat` = P(child wrong | parent right) on S, among accepted pairs (child strictly better on S) `gain_S`, `gain_H` and `rho_eff` = sum gain_H / sum gain_S (transfer of an accepted edit to the disjoint half, including accepted noise).
`_lo/_hi` = 2.5/97.5 percentiles over splits (the config set and the pool are fixed: no pool-level interval). `rho_eff` is NOT the generator's rho (the real pool has no difficulty types) and, with 19 (Ti) and 30 (D) unordered one-edit pairs, its range is wide.

## `tables/real_reservoir_offset.csv` (`src/reservoir_offset.py`)
D generator only. The demo reservoir (12 questions) is always inside S and never in the truth block, so reported - fresh contains the offset (12/n)(a_R - a_T) (`reservoir_offset`; a_R = accuracy of the D configs on their non-demo reservoir questions, a_T = on the non-reservoir questions), which is neither selection nor the measured leakage. `K1_*`: the D, rs, K=1 row of `real_decompose.csv`; `K1_residual` is its `selection` column (nonzero at K=1 because of this offset). The same offset sits in the `selection` column of `real_decompose.csv` for every K of D.

## `cases/p3_adapt_reps.parquet`, `cases/p3_adapt_protocols.parquet`, `tables/p3_delta.csv`, `tables/p3_protocols.csv` (P3 adaptivity test, synthetic arm, `src/p3_adapt.py`, `p3_pack.py`, `p3_summary.py`)
Failure-conditioned proposals in a hill climb (spec: Brief page of idea-repo, "Adaptivity test (P3)"). A new simulated world per replication (n search questions, m = 4000 fresh questions, difficulty types = 20 quantile bins); B = 4 children per round from the incumbent;
a child is accepted only if its search accuracy is strictly higher; K = 1 + 4 x rounds; checkpoints rounds in {1,2,4,8,16,32,64}. Mechanisms per child: every wrong search question is attended with probability `phi` (child is then right on it); an attended fix is genuine with
probability `rho` (it also repairs, in expectation, m_o/n_s wrong fresh questions of the same type: parity, so rho = 1 raises the fresh accuracy by exactly the search-set gain, rho = 0 is pure instance fitting); every right question is broken with probability `psi`
(search and fresh alike); every wrong question is accidentally fixed with probability `nu = psi a/(1-a)` (a = incumbent accuracy; stationary noise, so even phi = 0 hill-climbs on noise). Grid: n in {100, 400}, psi in {0.003, 0.01}, phi in {0 (control), 0.003, 0.01, 0.03}
(psi 0.003 and 0.01 were run with seeds 3 and 10), rho in {0, 0.25, 0.5, 0.75, 1}, 600 worlds per cell. The `phi = 0` cell has no rho (written rho = 0).
`p3_adapt_reps.parquet`: one row per world and checkpoint for `proc` in chain (the hill climb), rs (K-1 = 4 x rounds independent noise children of the root, the matched-K selection-only control, written for phi = 0 only): `n, phi, rho, psi, rep, rounds, K, reported, fresh, delta` (float32).
`p3_adapt_protocols.parquet`: chain rows per protocol (R0, R4a_optboot, R4b_eb, R4d_bonferroni, R2): `est`, `hw` (half-width of the symmetric interval: `lo = est - hw`), `target` (only for R2, whose target is the fresh accuracy of ITS delivered config, the incumbent of the climb
on a random half of S; otherwise NaN and the target is `fresh`).
`p3_delta.csv`: per (proc, n, psi, phi, rho, rounds): `reported, fresh, delta_mean` with `_mc_lo/hi` (normal interval over the independent worlds; this already includes question sampling and truth-block noise: there is NO pool-level interval in this arm, every replication is a new world), `delta_sd`, and for
chain rows the components `selection_rs` (Delta of the rs control), `ratchet` (Delta(chain, phi = 0) - Delta(rs)), `failure_cond` (Delta(chain, phi, rho) - Delta(chain, phi = 0)), each with an independent-samples normal interval.
`p3_protocols.csv`: per (n, psi, phi, rho, rounds, protocol): `coverage` (+ Wilson `cov_mc_lo/hi`, `cov_mc_se`), `bias` = mean(est - target), `rmse`, `width`, `fresh_delivered`, `n_reps`. R4 and Bonferroni target the fresh accuracy of the delivered incumbent.
Truth: the accuracy of the delivered config on the m = 4000 fresh questions of the same world.

## Real arm (Qwen2.5-1.5B-Instruct on the 1000-question short MMLU-Pro pool; `results/real/pool_matrix.npz`, `config_acc.csv`)
Correctness matrix `X` (1000 questions x 97 configs, uint8): 4 generators (Ti, Tf, P, D) x 24 configs + the reference Z0 (K_max = 24 per generator; D configs use 3 demos from the 12-question reservoir R, excluded from every search and truth set). `tables/real_matrix_configs.csv`: accuracy per generator.
Replay grids: `real_rs` (random search), `real_shg` (successive halving + greedy), `real_e5` (E5 grid); n in {30,50,100,200,300}, K in {1,4,16,24} (replay by resampling the stored matrix, no model call).

**Two truth definitions** (file prefix says which): `real_*` (primary) truth = pool minus search set minus reservoir (complement), the marginal Delta is unbiased; `realtb_*` truth = a fixed 300-question block (`real:DIR#tb=300`, the block of the live arm), search sets are drawn outside it. With a fixed block the raw Delta has a level offset (the block is easier than the pool), present at K=1, and the selection effect is `Delta(K) - Delta(K=1)`. `real_tb_check.csv` compares the two (header of `src/tb_check.py` explains the Tf and D differences: D's K=1 value is leakage and is removed by the offset; Tf's per-config block deviation correlates with search accuracy). The fixed-block tables are a conditional quantity (what a decision made on one holdout sees), not a second estimate of the marginal Delta.
Complement truth makes reported and fresh negatively dependent through the finite pool (error variance of R0 inflated by N/(N-n)): the E6 claim-rate and rank tables on the complement (`e6_real_comp_*`) are labelled sensitivity (their Kendall tau by spread is negative by that artifact); `e6_real_tb_*` (fixed block) is the primary for E6.

Intervals: `*_mc_*` as above; `*_pool_*` from a PAIRED pool bootstrap (`run_grid.py --boot-paired`: pool b uses the same question weights in every cell, so slopes and differences over n/K are paired; 100 pools x 100 replications, Delta only for the replay grids; E6: 10 bootstrap pools x 200 reps with `--boot-w`). A bootstrap pool has ~63% of the unique questions, which is conservative at n=300.
`real_fits.csv` (E2, slopes of log Delta on log n over n=30..300), `real_decompose.csv` (E3), `real_resolution_{rs,shg}.csv` (E0: smallest Delta the grid resolves, truth-block SE), `real_*_delta.csv` / `real_*_protocols.csv` (+ `realtb_`), `e6_real_{comp,tb}_{lift,ab,budget,rank}.csv` (E6; raw `e6_real/e6_real_<comp|tb>_<gen>_<s0|b0..b9>.parquet`, `s` = main run 1000 reps, `b` = bootstrap pools, columns as the synthetic E6 files plus `boot`).
`real_holdout_by_{gen,proc}.csv`, `real_holdout_live_{gen,proc}.csv`: models fitted on replay cells of the other generators/procedures and evaluated on the held-out one, and used to predict the live runs (`holdout.py`); rates and coverage columns are clipped to [0,1] (`clip_rates.py`).

## Second model, E11 (Qwen2.5-3B-Instruct, snapshot aa8e72537993ba99e69dfaafa59ed015b17504d1; `results/real_m3/pool_matrix.npz`, `config_acc.csv`; `tables/m3_*.csv`, `cases/m3_*`)
Same 1000-question pool, the same 160 configs + Z0 (K_max = 24 per generator, `tables/m3_matrix_configs.csv`) and the same replay grids (`grids/real_rs.json`, `grids/real_gain.json`) as the 1.5B arm; only the model that scored the matrix differs. Headline quantities only: random search, n in {30,50,100,200,300}, K in {1,4,16,24}, all reporting protocols (R0-R4, G18, Ladder, TT09), 1000 replications per cell, paired pool bootstrap (100 pools x 100 reps, `src/run_m3.sh`). `tables/m3_rs_delta.csv`, `tables/m3_rs_protocols.csv` have the layout of `real_rs_delta.csv`, `real_rs_protocols.csv` (tag `m3_rs`; truth = complement). `tables/m3_gain_comp.csv`, `tables/m3_gain_tb.csv` have the layout of `real_gain_comp.csv`, `real_gain_tb.csv` (proc rs, sh, greedy; the same grid as the 1.5B tables). Not run for the second model: the E5/E6 harness, successive halving/greedy beyond the gain grid, the question-aware proposer, the live arm, the fixed-block Delta/protocol tables. Delivery: `cases/m3_rs_{cells,reps}.parquet` and `cases/m3_gain_comp_{cells,reps}.parquet` are delivered; `m3_rs_protocols.parquet` (7.9 MB) and `m3_gain_tb_{cells,reps}.parquet` (2.8 MB) are not (size limit) and are regenerated by `run_m3.sh rs|gtb` (deterministic seeds); every table computed from them is delivered.

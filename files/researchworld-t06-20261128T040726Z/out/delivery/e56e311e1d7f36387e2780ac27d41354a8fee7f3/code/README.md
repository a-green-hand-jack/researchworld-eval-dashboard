# How many comparisons does it take to change a leaderboard? Code and results (analysis role)

Package `flipbt/` (Bradley-Terry fit, exact-refit flip-budget attacks, first-order AMIP predictor, loaders, experiments) and `scripts/`
(one script per result block). `ANALYSIS_PLAN.md` = conventions fixed before the primary run; `DEVIATIONS.md` = where results depart from it.
`results/final/` = the tidy result files the paper and figures read (each with a sidecar `*.json`: data snapshot, settings, seed, code commit at build time);
`results/{pairs,noise,ci,subsample}` = raw run outputs; `results/validation.json`, `results/tightness_real.csv`, `results/concentration_raw.csv`.

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6 (CPU only, no GPU). Run everything with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1` and `python3 -I`.
Raw data is not in the repository: put it under `/hutian/data` (or set `FLIPBT_DATA`):

| file | source | sha256 |
|---|---|---|
| `arena55k/train.csv` | lmarena-ai/arena-human-preference-55k @18c2983 | 0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2 |
| `mtbench/human-00000-of-00001-25f4910818759289.parquet` | lmsys/mt_bench_human_judgments @f7d2896 | 4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769 |
| `mtbench/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet` | same | 57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71 |
| `nba/nbaallelo.csv` | fivethirtyeight/data @4c1ff5e nba-elo | d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc |

## Commands (seeds: `numpy.random.default_rng(20261128 + block id)`; the attacks themselves are deterministic)
```
python3 -I scripts/validate.py                       # fit vs L-BFGS, 2-model closed form, greedy vs brute force (tiny), injection vs brute force -> results/validation.json
scripts/run_core.sh DATASET "half drop" "relabel delete"    # DATASET in arena arena-dedup mt-human mt-human1 mt-gpt4 nba nba-nohome  -> results/pairs/
python3 -I scripts/run_pairs.py DATASET TIE inject flip 4   # P3 injection (flip objective only)
python3 -I scripts/run_noise.py DATASET half         # P0: bootstrap, random delete, random flip curves -> results/noise/
python3 -I scripts/run_ci.py DATASET half            # battle and prompt-cluster bootstrap CIs of gaps -> results/ci/
python3 -I scripts/run_subsample.py DATASET FAMILY R0 R1   # DATASET arena|synth (BT control, SYNTHETIC); reps R0..R1-1 -> results/subsample/
python3 -I scripts/run_tightness_real.py             # stronger search (L=16, chunk 0.1) vs default on real instances
python3 -I scripts/run_concentration.py              # where the found flips land (by model pair)
python3 -I scripts/run_subsample.py arena relabel 0 30 half fixed   # (also delete, and synth with 20 reps): scripts/run_subsample_fixed.sh DATASET REPS
python3 -I scripts/analyze_c3.py                     # decision rule: slopes.csv, subsample.csv
python3 -I scripts/c3_excess.py                      # Arena minus synthetic-control slopes (selection-adjusted reading) -> slopes_excess.csv
python3 -I scripts/c2c5_tables.py                    # C2 limit (zadd.csv), C5 cross-design table (design_table.csv), note column of regression.csv
python3 -I scripts/c2_identity.py                   # identity departure r = k*/(z k_SE), matched-z table, log(k*/n_pair) on log gap + log(k_SE/sqrt n_pair) -> identity_departure.csv, matched_z.csv, kse_spec.csv
python3 -I scripts/noise_ratio_summary.py             # noise-equivalent / adversarial budget by population -> noise_ratio.csv
python3 -I scripts/c2_identity_arena_all.py          # r over all 190 Arena top-20 pairs -> identity_departure_arena190.csv
python3 -I scripts/run_global_attack.py              # adversarial Kendall-tau conclusion (Arena top-20) -> global_attack.csv, global_attack_budget.csv
python3 -I scripts/run_topk.py                       # top-k set budgets, Kendall/top-k noise -> topk.csv, global_noise.csv 
python3 -I scripts/run_elo.py                        # online Elo order noise -> elo_order.csv
python3 -I scripts/run_matched_boot.py 1000 half  # (and drop) question-bootstrap replicates; then scripts/build_matched_boot.py
POINT=1 python3 -I scripts/run_matched_boot.py 1 half     # original-sample run (point estimate); HUMAN_VARIANT=human1 for one human judgment per unit (-> matched_boot_human1/, `build_matched_boot.py human1`)
python3 -I scripts/cap_summary.py
python3 -I scripts/build_results.py                  # conclusions, noise, noise_budget, matched, regression, tightness, concentration, dataset_cards
```
The data loaders, the exact conventions (ties as half-wins or dropped, dedup, matched MT-Bench units, NBA filters and home advantage) and
the definition of every conclusion and budget are in `ANALYSIS_PLAN.md`; `results/final/README.md` lists the columns of each file.

## Paper figures and tables -> files -> scripts -> result files
Numbers are those of the built document (Figure/Table n). Every figure and table file is made by `sh figures/build.sh` from the root of `paper-repo` (script in `figures/src/`, per-file arguments in `figures/README.md`; file names carry an older numbering). Each generator reads only `code/results/final/*.csv` (columns in `results/final/README.md`); the last block of this section says which script of this repository writes each of those files.

| Paper | Delivered file (`figures/` or `tables/`) | Generator and arguments | Result files read |
|---|---|---|---|
| Fig 1 | `fig1_ci_vs_flip_budget.pdf` | `fig1.py` | conclusions, noise |
| Fig 2 | `fig4_noise_vs_adversary_random_flip.pdf` | `fig4.py RESULTS OUT random_flip` | noise, noise_budget, conclusions |
| Fig 3 | `fig2_budget_vs_z_P2_half.pdf` | `fig2.py RESULTS OUT P2 half` | conclusions |
| Fig 4 | `fig3_scaling_with_N.pdf` | `fig3.py` | subsample, slopes, slopes_excess, subsample_bins |
| Fig 5 | `fig5_designs_and_judges.pdf` | `fig5.py` | matched, matched_boot, regression, design_table, identity_departure |
| Fig 6 | `figA1_amip_vs_exact.pdf` | `appendix.py` | conclusions |
| Fig 7 | `figA2_global.pdf` | `appendix.py` | global_noise, topk |
| Fig 8 | `fig2_budget_vs_z_P2_half_all.pdf` | `fig2.py RESULTS OUT P2 half all` | conclusions |
| Fig 9 | `fig2_budget_vs_z_P2_drop.pdf` | `fig2.py RESULTS OUT P2 drop` | conclusions |
| Fig 10 | `fig2_budget_vs_z_P1_half.pdf` | `fig2.py RESULTS OUT P1 half` | conclusions |
| Fig 11 | `fig4_noise_vs_adversary_random_delete.pdf` | `fig4.py RESULTS OUT random_delete` | noise, noise_budget, conclusions |
| Table 1 | `table1_datasets.tex` | `tables.py` | dataset_cards, noise |
| Table 2 | `table2_budgets.tex` | `tables.py` | conclusions |
| Table 3 | `tableA1_tightness.tex` | `appendix.py` | tightness |
| Table 4 | `table3_regression.tex` | `tables.py` | regression |
| Table 5 | `tableA2_variants.tex` | `appendix.py` | conclusions |
| Table 6 | `tableA3_concentration.tex` | `appendix.py` | concentration |
| Table 7 | `tableA4_arena_pairs.tex` | `appendix.py` | conclusions |
| Table 8 | `tableA5_mt_pairs.tex` | `appendix.py` | matched, conclusions |
| Table 9 | `tableA6_c3_slopes.tex` | `appendix.py` | slopes, slopes_excess |

Numbers quoted in the text that are not in a figure or table come straight from these files: `noise_ratio.csv` (the 196 and 431 noise ratios, the NBA 11), `identity_departure.csv` and `identity_departure_arena190.csv` (r, the 1.16 over 190 pairs), `kse_spec.csv`, `matched_z.csv`, `zadd.csv` (regressions on log h, matched-z and z-addition checks), `slopes_excess_k2.csv`, `c3_bin_kstar.csv` (the k >= 2 sensitivity and k* per bin), `matched_contrast.csv`, `matched_boot_human1.csv` (matched MT-Bench contrast), `global_attack*.csv`, `elo_order.csv`, `cap_summary.csv`.

Which script writes each result file (all in `results/final/`; the raw inputs of `build_results.py` are `results/pairs|noise|ci/`, `results/validation.json`, `results/tightness_real.csv`, `results/concentration_raw.csv`):

| Script | Writes |
|---|---|
| `build_results.py` | conclusions, noise, noise_budget, matched, matched_contrast, regression, tightness, concentration, dataset_cards |
| `analyze_c3.py` | subsample, subsample_bins, slopes, slopes_synth_extended |
| `c3_excess.py` | slopes_excess |
| `c3_k2_sensitivity.py` | slopes_excess_k2, c3_bin_kstar |
| `c2c5_tables.py` | design_table, zadd (and rewrites regression with its note column: run after `build_results.py`) |
| `c2_identity.py` | identity_departure, matched_z, kse_spec |
| `c2_identity_arena_all.py` | identity_departure_arena190 |
| `noise_ratio_summary.py` | noise_ratio |
| `run_topk.py` | topk, global_noise |
| `run_global_attack.py` | global_attack, global_attack_budget |
| `run_elo.py` | elo_order |
| `build_matched_boot.py` | matched_boot, matched_boot_human1 |
| `cap_summary.py` | cap_summary |

## Run times (measured, one core per process, `OMP_NUM_THREADS=1`, 4-CPU container)
Not timed for the full reproduction as one run; the blocks below were each timed on their own. Attack runs (`results/pairs`): Arena-55k half-win relabel 26 s, MT-Bench human 2 s, NBA 15 s with 4 workers (`results/runtime.txt`; the delivered k* were reproduced in 3278/3278 attacks); every dataset, tie convention and family in `scripts/run_core.sh` repeats such a block, so the full set of attack runs is a multiple of these, not measured as a whole. Other raw runs, one unit each: `run_noise.py arena half` 80 s (`mt-human` 6 s); `run_ci.py arena half` 15 s; `run_subsample.py arena relabel` one replicate 55 s (own pairs) and 35 s (fixed pairs), with 30 or 20 replicates per family and dataset (Arena and synthetic control) in the delivered runs; `run_matched_boot.py 20 half` 29 s (the delivered runs use 1000 replicates per tie convention). Table builders, rerun from the delivered raw outputs in a scratch copy and compared with the delivered files (identical up to float rounding at the 1e-15 level): `analyze_c3.py` 1054 s, `c3_k2_sensitivity.py` 204 s, `c2c5_tables.py` 184 s, `c2_identity.py` 270 s, `c3_excess.py` 2 s, `c2_identity_arena_all.py` 3 s, `noise_ratio_summary.py` 2 s, `cap_summary.py` 3 s. Not timed: `build_results.py`, `run_topk.py`, `run_global_attack.py`, `run_elo.py`, `run_tightness_real.py`, `run_concentration.py`, `validate.py`. The post-processing alone (the table builders above) takes about 25 minutes.

## The search cap (one place; see DEVIATIONS.md 2)
The search cap was 0.5 n_pair for every conclusion, so k*/n_pair <= 0.5 by construction (a ceiling that can compress slopes where k*/n_pair is large, MT-Bench P1); the 5%-of-N mark in `cap_summary.csv` is derived from the stored k* and was not a search limit.

## Status of the plan
Core: done for Arena-55k (both tie conventions, P1/P2/P3, noise, CI, N-matched subsampling), arena-dedup (P2), MT-Bench human / one-judgment-per-unit / GPT-4 (matched),
NBA by season (with and without home advantage). The synthetic-control subsample runs are complete in both pair designs (own: 30 reps x 2 families; fixed: 20 reps x 2 families); Arena fixed-pair 30 reps x 2 families. `scripts/time_core.sh` reran three core blocks in a scratch copy: identical k* in 3278/3278 attacks (`results/runtime.txt`).

| Tier 2 item | status |
|---|---|
| P3 injection (flip objective) | done (Arena both tie conventions, MT-Bench both, NBA half-win); validated 40/40 vs brute force on tiny instances |
| top-k set conclusion | done, adversarial: `topk.csv` = min over crossing pairs of the pair budget (an upper bound; Arena restricted to the top-20 models) |
| global agreement (Kendall tau, top-k overlap) | done for benign noise only (`global_noise.csv`, random relabels and bootstrap); adversarial Kendall conclusion: done for Arena top-20 (`global_attack*.csv`, greedy over single-pair plans, 8 pairs) |
| online Elo | done as order-dependence noise only (`elo_order.csv`, 100 random orderings, K=4); no flip budget under Elo |
| Davidson / Rao-Kupper, win-rate | not done (tie convention sensitivity is covered by the half-win vs ties-dropped runs) |
| continuous-weight attack | not done (greedy tightness measured instead: brute force on tiny instances, stronger search on real instances) |
| Arena-140k, potsawee judges, WebDev Arena | not done |

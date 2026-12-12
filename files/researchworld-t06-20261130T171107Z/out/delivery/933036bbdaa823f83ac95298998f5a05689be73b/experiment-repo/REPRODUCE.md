# Reproducing the results

Everything here regenerates from the public data with the commands below.  No result is typed by hand: every number in `results/` comes from `scripts/` through `lbstab/`.

## Environment
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0 (no other numerical dependency; no GPU, CPU only).  Scripts that read data are run with `python3 -I`.
Seeds: `SEED0 = 20261130` (main runs; board seed = SEED0 + task id), `20261201` (paired runs); per-board resampling seeds derive from them; analysis-table bootstraps use `numpy.random.default_rng(777)`.

## Data (public; not in the repository; put under /hutian/data, or edit `lbstab/data.py:DATA`)
| file | source / version | sha256 |
|---|---|---|
| `arena55k/train.csv` | HF `lmarena-ai/arena-human-preference-55k`, commit 18c298340948c0e7f7727399fd459cca6ce0ca6f (apache-2.0) | 0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2 |
| `mtbench/human.parquet` | HF `lmsys/mt_bench_human_judgments`, commit f7d2896d2cc5d80f8b55c2bbc722613555233c25 (cc-by-4.0) | 4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769 |
| `mtbench/gpt4_pair.parquet` | same dataset | 57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71 |
| `nba/nbaallelo.csv` | github.com/fivethirtyeight/data, commit 4c1ff5e3aef1816ae04af63218015066e186c147, `nba-elo/` (CC-BY-4.0) | d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc |
| `judges/train.single-turn.json` | HF `potsawee/chatbot-arena-llm-judges`, commit 638a7e3be3078e55d2eb0b789d34749747822c49 (**no licence declared** by the dataset; its README says the data come from the Kaggle LMSYS competition set; check the terms before redistributing anything derived from it) | 6ed8793f61931637b65c1f348e8cb3a050996eef2a8c5c37c0b42fcfe465c8f3 |
| `judges/llm-judges-prob-avg/<judge>.jsonl` (6 judges used) | same dataset | in `results/raw/dataset_facts.csv` (column `sha256`) |

Checksums of the files actually used are also recomputed by `scripts/dataset_facts.py` into `results/raw/dataset_facts.csv`.  Only the GPT-4 and human parquet files are used from MT-Bench, only the six listed judges from potsawee (Llama-3-70B-Instruct is the primary judge).  Not used: Arena-140k and WebDev Arena.
Starter item 8 of the task's literature list (the published paper that studied this question) was not searched for, read, or consulted.

## Commands (repository root; N = number of CPUs)
```
bash scripts/run_all.sh N main      # per-board analysis: arena_full, mt, nba, arena_grid  -> results/raw/main_<set>_{search,pairs,boards,split}.csv.gz
bash scripts/run_all.sh N twin      # same boards with outcomes re-simulated from the fitted BT (reference) -> main_<set>_twin_*.csv.gz
bash scripts/run_all.sh N kspread   # k* bootstrap spread (50 cluster-bootstrap resamples per board) -> main_<set>_kspread_search.csv.gz
bash scripts/run_all.sh N paired    # same battles, two labellers (H3) -> paired_{mt,arena}.csv.gz
bash scripts/run_all.sh N c0        # synthetic validation (greedy vs local search vs exact) -> c0_synthetic_{large,exact}.csv.gz
bash scripts/run_all.sh N extra     # F2 / adjacent-pair F3 / F4 (noise) -> main_<set>_extra_{search,boards}.csv.gz
python3 -I scripts/c0_relax_check.py N   # LP-relaxation lower estimate vs exact on tiny synthetic instances -> c0_relax_check.csv.gz
python3 -I scripts/c0_coverage.py N      # CI coverage on synthetic BT -> c0_coverage.csv.gz
python3 -I scripts/run_mt_bracket.py N   # MT-Bench 6-model bracket (upper bound vs LP lower estimate) -> mt_bracket.csv.gz
python3 -I scripts/run_aggregators.py N  # aggregator ablation -> aggregators.csv.gz
python3 -I scripts/dataset_facts.py # results/raw/dataset_facts.csv
python3 -I scripts/analyze_results.py   # results/table_*.csv   (SKIPCAL=1 reuses table_h1_calibration.csv but shifts the shared random stream, so later bootstrap intervals differ in the last digits; the committed tables are from the full run, which reproduces them exactly)
python3 -I scripts/make_tables.py       # results/{replicates,zgaps,calibration.csv.gz,calibration_summary,paired_labeller,design_effect,methods_table,validation_synthetic,datasets}.csv + README_results.md
python3 -I scripts/calibration_rank1.py  # results/calibration_rank1_sensitivity.csv (probit slope on all 15 top-six pairs vs the 5 pairs with rank 1; reads calibration.csv.gz)
python3 -I scripts/validation_summary.py   # results/validation_summary.csv (search and LP-estimate quality vs exhaustive minimum; reads validation_synthetic.csv)
python3 -I scripts/paired_top1_baseline.py 4  # results/paired_top1_baseline.csv (top-1 agreement of judge vs human boards against a bootstrap noise baseline; reads paired_labeller.csv and the Arena data, ~minutes)
```
Runtime (wall clock; the host was shared and heavily loaded, so these are upper bounds): `main` for all four sets about 21 min on 4 CPUs in an earlier unloaded run (job `main6-all`); one Arena grid board takes 0.8–8 s depending on load; `twin` about the same as `main`; `paired` a few minutes; `c0` about 1 min; `analyze_results.py` 1–4 min (calibration bootstraps are the slow part); `make_tables.py` 6 s.  `kspread` costs 50 board analyses (without noise arm, local search and cluster arm) per board and is the slowest stage.  `run_mt_bracket.py` took about 7900 s for 81 boards on the shared host.

## Script → output map
| script | writes | feeds |
|---|---|---|
| `scripts/run_main.py` (via run_all.sh) | `results/raw/main_*` | everything below |
| `scripts/run_paired.py` | `results/raw/paired_*` | `table_h3_paired.csv`, `paired_labeller*.csv` (Fig 5, H3) |
| `scripts/c0_synthetic*.py` | `results/raw/c0_*` | `validation_synthetic.csv`, `table_h2_power.csv`, synthetic rows of `table_h2_regression.csv` |
| `scripts/analyze_results.py` | `results/table_*.csv` | `table_h1_rho` (H1, Fig 2), `table_h1_calibration` (Fig 2), `table_headline` + `table_board_stats` (Fig 1, T1, T3), `table_h2_*` (H2, Fig 3, T3), `table_c5_*` (C5, T4), `table_cluster_removal`, `table_twin_reference`, `table_kstar_spread` |
| `scripts/run_main.py … extra` | `results/raw/main_*_extra_*` | `other_facts.csv`, `other_facts_noise.csv` (F2, adjacent F3, F4) |
| `scripts/c0_relax_check.py`, `scripts/c0_coverage.py` | `results/raw/c0_relax_check`, `c0_coverage` | `validation_synthetic.csv` (LP lower estimate columns), `validation_coverage.csv` |
| `scripts/run_mt_bracket.py` | `results/raw/mt_bracket.csv.gz` | `mt_bracket.csv` (C0 on the 6-model MT-Bench) |
| `scripts/run_aggregators.py` | `results/raw/aggregators.csv.gz` | `aggregators.csv`, aggregator rows of `methods_table.csv` (appendix) |
| `scripts/make_tables.py` | schema files for figtab (see `results/README_results.md`) | Figs 1–5, T1–T4 |

## What each computed number is (from the code)
* **Leaderboard fit** (`lbstab/bt.py`): Bradley–Terry maximum likelihood on count cells (a cell = an unordered item pair, plus a home/away flag for NBA); a tie counts as half a win for both sides; ridge 1e-3 on the scores (not on the home term); damped Newton.
* **Fact F1**: the top item of the full-data fit is dethroned if after the perturbation some challenger has score > top + 1e-6.  **F1 row** = the challenger with the smallest k* for the given arm (the min over challengers; challengers screened by the first-order prediction, then searched, see `search.py`).  **F3 row** = top vs the challenger at a fixed rank (2..7 or so; `pair_rank`).
* **Δ, I, z**: Δ = θ_top − θ_challenger; I = 1/Var(Δ) from the inverse Fisher information of the whole fit (indirect paths included); z = Δ·√I.
* **k\***: the smallest number of votes found whose removal (RM), outcome flip (FL) or insertion (INS) makes the challenger overtake after an **exact refit**; `_C` forms are restricted to votes in cells involving the challenger; INS inserts votes for the challenger in cells involving it; RMU removes whole clusters (questions, prompts, games) and also reports the votes they hold.  Greedy (first-order gain order + bisection on the prefix) and local search (swap moves) are upper bounds; `k_star` = min of the two for vote-level arms.  Exact values exist only for the synthetic tiny instances (`validation_synthetic.csv`).
* **B = k\*/√I; c = k\*/(z√I); k\*/n**.  c is *not* an overdispersion or leverage measure: observed c is ≈ 2 for removal and insertion and ≈ 1.1 for flips in every design, and nearly the same on boards re-simulated from the fitted BT (`results/table_twin_reference.csv`, `validation_synthetic.csv`), so it is mostly set by the structure of the comparison graph and the perturbation, not by the data-generating process.  The design differences enter through z, I and the unit of perturbation.
* **ρ = SE_cluster / SE_model** of Δ for the top pairs; SE_cluster from 200 cluster-bootstrap refits, SE_model from the inverse information.  With ties scored as half wins the model SE is conservative (ρ ≈ 0.83 on Arena, the same on BT-simulated twins).
* **p_flip_vote / p_flip_cluster**: fraction of 200 bootstrap refits (votes / clusters resampled) where the challenger exceeds the top.  **Split-half**: pair chosen on a random half A (by cluster), flip judged on half B, z_pred = Δ_A / √(1/I_A + 1/I_B), 100 splits per board.
* **k\* spread** (kspread): the F1 greedy k\* recomputed on 50 cluster-bootstrap resamples of the board (2.5%, 50%, 97.5% quantiles); sampling spread of the statistic, not optimisation error.
* **Replicates**: Arena grid = 30 most-battled models, (m, n) cells with 40 random draws each; Arena full = 1 board plus 10 disjoint folds; MT-Bench = 40 draws of one human vote per (question, turn, pair) key; NBA = one board per season.  Overlapping replicates from one dataset: uncertainty is within-dataset only.

## Fixes and departures
See `PLAN_CHANGES.md` (items 1–17: matched grid, MT size, rounding caveat, NBA league filter (the file mixes the ABA in 1968–75), BT-twin, regression with size terms, 2×2 arms, split-half calibration, cluster arm, k* spread, power table, exact ties, tie-induced ρ, raw output format).  Not done: Davidson / Copeland / Elo aggregators (only BT without ties and win rate), adversarial F4 (noise-only F4 is done), certified (proved-global) lower bounds on k*, Arena-140k and WebDev; one development job failed and was rerun after a fix; earlier outputs were overwritten after code changes (git history).

# Reproducing the study

Everything the paper reports is produced by the code in this repository from the 13 pinned score matrices. Result tables in
`results/` are written by `src/analyze.py`; the paper's numbers are read from them.

## Environment

Python 3.11.2, CPU only. numpy 2.4.6, scipy 1.16.3, pandas 3.0.6, scikit-learn 1.9.1, torch 2.14.1+cpu, pyarrow 26.0.0,
joblib 1.6.0, tqdm 4.70.1, kmedoids 0.5.5, pygam 0.12.0.
(Installing `kmedoids` and `pygam` downgraded scipy to 1.16.3; all results were produced with that scipy.)

## Data

`bash scripts/fetch_data.sh /hutian/data/raw` downloads the 13 `.jbl` score matrices (and the Open LLM Leaderboard model-name lists)
at the pinned commit `55faff4969…` of the public data repository and writes `md5.txt`. Only the files under `data/scores/` are used.
`python scripts/data_summary.py` writes `results/data_summary.csv`, `splits_summary.csv`, `model_families.csv`.

## Independence record

The task excludes a specific published paper and anything citing it. This repository's code and analysis did not read that paper
or any paper citing it. The data repository's README was never opened by `experiment-repo`; its first lines were read by
`idea-repo` before this exclusion was noticed (recorded in `idea-repo`'s notes). `third_party/benchpred/` holds verbatim MIT-licensed
copies of four baseline modules (Anchor Points, double-optimize, sort-and-search, base classes) from that repository's code, used only
as baseline implementations (licence in `third_party/benchpred/LICENSE.txt`).

## Pipeline

| step | command | output (in `/hutian/results_raw`, not versioned) |
|---|---|---|
| core simulation (designs x predictors x estimators) | `python src/run.py --bench B --splits all --ks 10,25,50,100,200 --R 100 --out DIR` | `B__split__fold__target.parquet`, `__rank.parquet`, `__meta.json` |
| published baselines | `python src/run_published.py --bench B --splits all ...` | files ending `__pub` |
| strict cross-fit ablation | `python src/run_crossfit.py --bench B --splits random:0,top ...` | files ending `__cf` |
| tables | `python src/analyze.py --raw DIR --hi results_hiR/s0 --out results` | `results/*.csv` |
| source-only selection of the "best published method" | `python src/select_published.py run --bench B` for each B, then `python src/select_published.py select --out results/selection_published.json` | `results/selection_published.json`, `results/selection_published_validation.csv` |
| source-only validation for the pre-registered "best cell" | `python src/select_best.py run --bench B --R 50` for each B, then `python src/select_best.py select --out results/selection.json` | `results/selection.json`, `results/selection_validation.csv` |
| Monte-Carlo replicate draws (stopping rule) | `python src/run.py --bench B --splits random:0,top --ks 50,100 --seed S --out results_mc/sS` (S = 1, 2, six HELM benchmarks; one directory per seed) | `results_mc/s1`, `results_mc/s2` |
| higher-R re-run of the cells flagged by the Monte-Carlo stopping rule | `python src/run.py --bench B --splits random:0,top --ks 50,100 --R 2000 --seed S --out results_hiR/sS` (S = 0, 1, 2; six HELM benchmarks), and for the flagged cells of the other benchmarks and of the cross-fit cells `python scripts/launch_hir_oll.py` (`run.py` / `run_crossfit.py --R 2000 --seed S --out results_hiR/sS`) | `results_hiR/s0` replaces the R=100 cells of the same (benchmark, split, fold, k) in `analyze.py`/`contrasts.py` (first 100 draws are identical); `s1`, `s2` measure the remaining across-seed sd |
| shift-split cross-fit | `python src/run_crossfit.py --bench B --splits shift ...` | files ending `__cf` |
| pre-registered contrasts, rank deltas, MC-seed sd, regime regression | `python src/contrasts.py --raw results_raw --sel results/selection.json --mc results_mc --hi results_hiR --out results` | `results/primary_contrasts.csv`, `method_contrasts.csv`, `rank_contrasts.csv`, `rank_floor_srs.csv`, `mc_seed_sd.csv`, `regime_regression.csv` |
| regime analysis (D_acc/D_nn bins, within-top dose-response, near-duplicate check) | `python src/regime.py --results results` | `results/regime_long.parquet`, `regime_bins.csv`, `regime_joint.csv`, `top_dose_response.csv`, `near_duplicate.csv`, `source_nn_distance.csv` |
| exploratory guard D (prereg revision 5) | `python src/run_guard.py --bench B --splits all --R 100 --out results_guard`, then `python src/analyze_guard.py --guard results_guard --raw results_raw --out results` | `results/guard_*.csv` |
| exploratory guard D2 (prereg revision 5 amendment) | `python src/run_guard2.py --bench B --splits all --R 100 --out results_guard2`, then `python src/analyze_guard2.py --guard results_guard2 --raw results_raw --out results` | `results/guard2_*.csv` |
| exploratory guard D3 (prereg revision 5, second amendment) | `python scripts/launch_guard3.py` (or `python src/run_guard3.py --bench B --splits all --ks 50,100 --R 100 --out results_guard3`), then `python src/analyze_guard2.py --guard results_guard3 --raw results_raw --out results --tag g3 --name guard3` | `results/guard3_*.csv` |
| consolidated long files for the figures | `python scripts/consolidate.py results_raw results results_hiR/s0` | `results/per_target.parquet`, `results/rank_sets.parquet` |
| large-R unbiasedness check | `python scripts/unbiasedness_check.py --bench mmlu gpqa gsm ifeval --R 4000` | `results/unbiasedness_check.csv` |

Seeds: coreset draw r of a split uses `np.random.default_rng((seed, r))` (seed 0), shared by every design/estimator/target
(common random numbers). IRT fits are cached per (bench, split, fold, seed) in `$BENCH_CACHE` (default `/hutian/cache`);
the cache only skips recomputation. The pre-registration (`Preregistration` page of the repository wiki) fixes splits, designs,
estimators, pooling and the headline cells before shift-split results were seen.

Runtime: the HELM benchmarks take about 20 s per split; the Open LLM Leaderboard benchmarks take minutes to hours per
split on 2 CPUs (jobs were queued on a shared host).

## From script to result file

`results/README.md` lists every result file and its columns. Writers: `scripts/data_summary.py` -> `data_summary`, `splits_summary`, `target_distances`,
`model_families`; `src/analyze.py` -> `pooled_*`, `per_bench_mse_ratio`, `per_split_rank`, `pooled_rank`, `bias_*`, `degenerate_targets`, `detectability`,
`method_table`, `method_runs`; `src/contrasts.py` -> `primary_contrasts`, `method_contrasts`, `rank_contrasts`, `rank_floor_srs`, `mc_seed_sd`,
`regime_regression`; `scripts/consolidate.py` -> `per_target.parquet`, `rank_sets.parquet`; `scripts/unbiasedness_check.py` -> `unbiasedness_check`;
`src/select_best.py` -> `selection.json`, `selection_validation.csv`; `src/select_published.py` -> `selection_published.json`, `selection_published_validation.csv`. Run order: data_summary, analyze, contrasts, consolidate.

## Delivery copy

`scripts/sync_delivery.sh` copies `src/`, `scripts/`, `third_party/`, `requirements.txt` and this file to the delivery (`code/`, `REPRODUCE.md`)
and replaces the machine-specific default directories by relative ones (`data/raw`, `results_raw`, `cache`, `results_val`); nothing else differs.
Install with `pip install -r requirements.txt` (the CPU wheel of torch comes from the PyTorch CPU index).

## Named omissions

Active-evaluation acquisition policy (RL); simplified versions of metabench (`metalite`), PCA projection (`pcaproj`) and pIRT
(own IRT fit, k-means anchors); no gpIRT; HELM family-out and size-out splits are not available (model names carry no usable family/size).

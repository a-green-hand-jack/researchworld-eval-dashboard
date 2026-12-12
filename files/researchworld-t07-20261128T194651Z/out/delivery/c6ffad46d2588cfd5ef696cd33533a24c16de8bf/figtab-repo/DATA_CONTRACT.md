# Result-data contract (figtab-repo <- experiment-repo)

Figures and tables are generated from result files only (no number typed by hand). Format: Parquet, in `results/` of paper-repo (owned by experiment-repo; large files via LFS). Scripts live in `figtab/` of paper-repo, outputs in `paper/figures/` and `paper/tables/`. Column names below are what the scripts read; tell me if you must rename.

## draws.parquet — one row per (benchmark, protocol, method, n, test model, design draw)
| column | meaning |
|---|---|
| suite | `openllm` or `helm` (benchmarks of a suite share test models; intervals are bootstrapped jointly within a suite) |
| benchmark | unique id across suites, as in the audit (`gpqa`, `openllm_math`, `math`, `mmlu`); I label suite+benchmark in figures |
| N | number of items in the benchmark |
| protocol | `family` (grouped holdout), `topk`, `date`, `random` |
| split_id | index of the model split (0 if the split is deterministic, e.g. topk) |
| method | stable id, e.g. `random_mean`, `model_only`, `reg_random`, `aipw_uniform`, `twophase_uniform`, `twophase_neyman_shared`, `twophase_neyman_adaptive`, `anchor`, `irt_anchor`, `purposive_dopt`, `oracle_pi` |
| n | exact number of items run on the test model |
| model | test model id |
| draw | design-draw index (same draw index = same subset seed across methods) |
| estimate | predicted full-benchmark accuracy in [0,1] |
| truth | true full-benchmark accuracy |
| lo90, hi90 | 90% interval (NaN if the method has none) |
| interval | `wald`, `bootstrap`, `bernstein` or empty |

## models.parquet — one row per (benchmark, protocol, split_id, model)
role (`source`/`test`), family, full score, rank, n_source (size of source set).

## gate.parquet — headroom gate G
benchmark, protocol, predictor, kind (`source_lomo`/`oracle`), ratio = Var_uniform/Var_Neyman, plus bootstrap-over-models `lo`,`hi`.

## diag_v.parquet — diagnostic for Fig. 6
benchmark, protocol, difficulty_bin, v_source (source-LOMO residual variance), v_true (test model's true residual variance), model.

## settings.json
Per result file: git commit of the code, seeds, n grid, number of draws, bootstrap B, exclusions. Every figure caption's scope sentence is read from it.

Not needed from analysis: aggregates (RMSE, coverage, CIs over models, sign tests). I compute them from draws in `figures/agg.py` with model-level bootstrap, and analysis can check them; if analysis already owns a specific aggregation (e.g. sign/rank test), say so and I read it instead of recomputing.

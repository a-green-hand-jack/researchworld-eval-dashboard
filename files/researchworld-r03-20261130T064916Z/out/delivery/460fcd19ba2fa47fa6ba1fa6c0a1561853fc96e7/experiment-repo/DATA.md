# Data

All matrices are built by rules on names, split labels, subset counts, language tags and the observed mask; no rule looks at a score (PREREG.md).

| matrix | source (pinned) | cell | block used |
|---|---|---|---|
| MTEB, block **A** | github.com/embeddings-benchmark/results @ `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` (CC0-1.0) | `main_score` averaged over the `hf_subsets` of the task's canonical split (split with most models; ties test > validation > dev); a model whose subset count differs from the task's modal count is missing for that task; `*SpeedTask` excluded; one revision per model dir (most tasks) | greedy peel of the observed mask to a complete block: **95 models x 177 tasks** |
| MTEB, full matrix (before blocks) | same | same | **535 models x 1167 tasks, observed fraction 0.111** | 
| MTEB, block **E** | same | same, English-only tasks (`eng-Latn`) | **82 models x 68 tasks** |
| MTEB, setting **B** (sparse) | same | same | tasks with >= 40 models and models with >= 30 such tasks, iterated: **323 models x 505 tasks**, observed fraction 0.342 (55,853 of 163,115 cells; every model has >= 31 and every task >= 40 observed cells) |
| Open LLM Leaderboard (OLL) | HF dataset `open-llm-leaderboard/contents` @ `9c09a7cae43334062a82cb164f2ef255013dafa2` | raw score of IFEval, BBH, MATH Lvl 5, GPQA, MUSR, MMLU-PRO; models with all six | N = 6 (family = `Base Model` field) |
| HELM Lite v1.13.0 | `crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json` | the 10 core-scenario scores; dense part | 91-model table peeled to complete |
| LiveBench | HF dataset `livebench/model_judgment` @ `9704e5da7bfbefe75ac1482a13de827127295993` | mean judged score per model x category | dense part |

* `data/derived/` (committed, 3.6 MB) holds the extracted MTEB long table (`mteb_long.parquet`), model metadata, task types and per-model first-commit dates (`mteb_first_commit.json`, used as the release date in the temporal-shift experiment; `model_meta.release_date` exists for 13% of block-A models only). Raw checkouts are not committed (3.2 GB MTEB checkout; OLL/LiveBench dataset cards declare no licence, so they are fetched, not redistributed).
* Scores are standardised per benchmark with **history-model** mean/SD only (inside each split). The primary error unit is RMSE in these history-standardised units; raw points x100 are also stored (`rmse_raw`).
* Costs for the cost-aware experiment: median `evaluation_time` per task over all models having it, clipped to [1, 1e5] s (many tasks sit at the 1 s clip; a limitation).
* The data live outside the repository at `/hutian/data/{mteb-results,derived,oll,helm,livebench}` in the sandbox paths hard-coded in `src/mteb_matrix.py` and `src/llm_boards.py`.

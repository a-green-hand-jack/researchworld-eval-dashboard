# Data: versions, dates, checksums, licence notes

All inputs are public and need no account. They are fetched by `python3 scripts/fetch_data.py <dir>` (set `LB_DATA=<dir>`); fetch date 2026-11-25 (UTC); the
sources were frozen by the task on 2026-10-27 (shas below). Checksums of every fetched file except the `results` clone (identified by its git commit) are in
`data_checksums.sha256` next to the data (copy: `results/data_checksums.sha256`).

| dataset | source | version / sha | date of the snapshot | used for | size | licence |
|---|---|---|---|---|---|---|
| HELM MMLU | `https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/` (303 files, summary JSONs, `groups/json/` per-subject tables) | release v1.13.0 (`summary.json` date 2025-01-10) | 2025-01-10 | second leaderboard: 79 models x 57 subjects, EM; status quo = unweighted mean ("All Subjects - EM"); SE from the reported number of eval instances (binomial) | ~11.4 MB | not declared (bucket and site carry no licence for the score data; the HELM code repository is Apache-2.0). We assert none. |
| Open LLM Leaderboard `results` | `https://huggingface.co/datasets/open-llm-leaderboard/results` | git commit `aa81ecc38fdc5708254b833923368970efdf5ef5` | last update 2025-03-15 | main arena: 39 leaf tasks (IFEval, BBH x24, MATH L5 x7, GPQA x3, MUSR x3, MMLU-PRO) of 4,496 models, latest evaluation per model, in the leaderboard's own normalised units; 10,509 `results_*.json` files in the clone | ~13.6 MB | not declared (no dataset card). We assert none. |
| Open LLM Leaderboard `contents` | `https://huggingface.co/datasets/open-llm-leaderboard/contents` | git commit `9c09a7cae43334062a82cb164f2ef255013dafa2`, `data/train-00000-of-00001.parquet` | last update 2025-03-20 | model metadata (Type, Base Model, Merged, Flagged, Hub License), the official `Average` (status-quo check), n=6 aggregated task columns (solver validation only), fine-tune/base pairs for the plausibility scale | 1,109,997 bytes; sha256 `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5` | the card has no licence field (each row has a `Hub License` column of the model, which is not the licence of the table). We assert none. |

Derived: `oll_results_parsed.parquet` (`scripts/parse_oll_results.py`, one row per result file, sha256 `4e30e644ae33a11d15f0bac25d7aaae8e68b1350988235ed11ace31e4f72dbab` for the file we used; parquet bytes can differ across library versions: compare the contents).
HELM score table `groups__mmlu.json` sha256 `18ad1a09b793ce16c7dc98d805b63feef411e64f74ba5483b115eecde716d271`.

## Checks of the status quo (all passed; see `scripts/` and `src/data.py`)
* HELM: our unweighted mean of the 57 subject EM columns equals the page's "MMLU - All Subjects - EM" to 1e-15.
* OLL: our official aggregate `S @ w` from the leaf scores of `results` reproduces the `Average` column of `contents`: absolute error mean 1.4e-4, 99th percentile 1.8e-3, maximum 4.0e-3, exact (<1e-6) for 76.9% of models. The residual comes from models with several result files whose frozen snapshot differs from the evaluation behind the `contents` row; per model we use the file whose aggregate is closest to the `contents` Average (ties: latest date). The solver arena uses the leaf-score aggregate as the status quo (self-consistent); the discrepancy is reported, not hidden.
* Missing values: the 10,504 parsed result files cover 4,506 distinct model names; a model is kept if it has a `contents` row and all 39 leaf scores (4,496 kept, 10 dropped); no imputation (counts in `results/tables/data_audit.csv`). `contents` has 4,576 rows (4,497 distinct `fullname`).
* Not used: the original MMLU data (cais/mmlu), per-run HELM logs, any paper or page about the research question (see REPRODUCE.md, independence record).

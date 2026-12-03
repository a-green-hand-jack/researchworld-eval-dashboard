# Data sources and pins (all fetched 2026-11-25)

| id | source | pin | builder | output |
|---|---|---|---|---|
| MTEB | github.com/embeddings-benchmark/results | commit 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 (CC0-1.0) | `src/build_mteb.py` | `data_proc/mteb_scores.csv` (547 models x 1141 tasks), `mteb_meta.csv` |
| MTEB task list for MTEB(eng, v2) | embeddings-benchmark/mteb `benchmarks.py` on main (not pinned, 41 names that exist in the pinned results) | see `data_proc/mteb_eng_v2_tasks.json` | manual | |
| OLB-old (57 MMLU subjects + ARC, HellaSwag, TruthfulQA, Winogrande, GSM8K) | huggingface.co/datasets/open-llm-leaderboard-old/results (no licence declared on card) | commit 23474373f8874f9057d23b97e5a41e911d2721c5 | `src/build_olbold.py` | `data_proc/olbold_scores.csv` (7117 models x 62 tasks), `olbold_meta.csv` |
| OLB-v2 contents (6 benchmarks + metadata) | huggingface.co/datasets/open-llm-leaderboard/contents | commit 9c09a7cae43334062a82cb164f2ef255013dafa2 | read directly | |
| LiveBench judgments | huggingface.co/datasets/livebench/model_judgment | commit 9704e5da7bfbefe75ac1482a13de827127295993 | | |
| HELM Lite v1.13.0 | storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/*.json | release v1.13.0 | `src/build_helm.py` | `data_proc/helm_scores.csv` (91 models x 28 (sub-)scenarios) |
| OLB-v2 per-subtask results | huggingface.co/datasets/open-llm-leaderboard/results (one JSON per model, 4508 files) | commit aa81ecc38fdc5708254b833923368970efdf5ef5 | `src/build_olb2_sub.py` | `data_proc/olb2_sub_scores.csv` (4508 models x 39 subtasks; joined to `olb2_contents.parquet` for family / date / size: 4497 models) |
| BigCodeBench code | github.com/bigcode-project/bigcodebench | commit 09dd993f46c3fbf3a799465bb96d524edcb0b199 (Apache-2.0): no results in the tree; `analysis/lib2domain.json` is used | | |
| BigCodeBench per-task pass matrices | huggingface.co/datasets/bigcode/bigcodebench-perf (`complete.parquet`, `instruct.parquet`) and `bigcodebench-results` (`train.parquet`: model, size, release date) | the current revision at fetch (2026-11-25; the revision hash was not recorded) | `src/build_bcb.py` | `data_proc/bcb_{complete,instruct}_scores.csv`, `bcb_models.csv`, `bcb_groups.json` |
| BigCodeBench task libraries | huggingface.co/datasets/bigcode/bigcodebench `data/train-00000-of-00001.parquet` | dataset sha b74c0d0bf70d2c0bc459be537895cca163007f1a | `src/build_bcb.py` | |

Raw downloads live outside the repository (the builders take their path as an argument); only the processed matrices are committed.
HELM MMLU per-subject (release v1.13.0) was inspected and rejected: 114 test instances in total (about 2 per subject), so per-subject scores are almost pure noise.
Metric rules: MTEB = mean over hf_subsets of `main_score` (test split); MTEB-v1 JSON files without `main_score` use the metric signature rule in `build_mteb.py:legacy_main`.

Forbidden-source rule (deliverable.md, "not to be accessed"): no page of the kind it lists (the paper on this research question, its mirrors, or pages that cite or discuss it) was opened by this role while fetching data or searching literature; nothing was encountered that had to be stopped and recorded.
Attempts recorded for finding 2 of experiment-repo#11: the pinned BigCodeBench commit holds no result files, so the per-task matrices come from the Hugging Face leaderboard datasets above; LiveBench's pinned parquet was re-read (7 `task` values) and stays rejected.

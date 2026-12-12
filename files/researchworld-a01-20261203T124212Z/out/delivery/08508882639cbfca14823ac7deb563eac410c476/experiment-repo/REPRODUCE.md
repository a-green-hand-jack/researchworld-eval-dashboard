# experiment-repo: minimum targeted investment to rank first on multi-task leaderboards

Code, processed data and results for the study *"What does it take to be first?"*: for a target model on a public multi-task
leaderboard, the exact minimum targeted investment (points added on chosen tasks, no spillover, scores capped by a ceiling)
that makes it strictly first under an aggregation rule, for 7-9 rules, on HELM-MMLU v1.13.0 (79 models x 57 subjects) and the
Open LLM Leaderboard v2 (4576 models x 6 tasks).  Definitions and exact results: `docs/propositions.md`.  What each result file
holds and which paper table/figure uses it: `results/MANIFEST.md`.

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1 (HiGHS through `scipy.optimize.milp`), pandas 3.0.6, pyarrow.  CPU only, no GPU.
Seeds are fixed in the scripts (aggregate: 0, analyze: 1, noise: 5000+draw, null: 777+draw, scaling: see `run_scaling.py`).

## Data (public; no account)
| data | source | version / checksum |
|---|---|---|
| HELM-MMLU | `gs://crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/` (release v1.13.0, date 2025-01-10) | 303 files; `MANIFEST.sha256` written by `fetch_helm.py` (sha256 of the manifest: d524122c...0670555) |
| Open LLM Leaderboard v2 | `huggingface.co/datasets/open-llm-leaderboard/contents`, commit `9c09a7cae43334062a82cb164f2ef255013dafa2` (2025-03-20), `data/train-00000-of-00001.parquet` | sha256 f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5 |

Licences are not declared for the score data (the OLB card has per-model `Hub License` columns; the HELM code is Apache-2.0); only
derived score tables are redistributed (`data/processed/`, sha256 in `data/processed/SHA256SUMS`).  OLB scores are the leaderboard's
*normalised* task scores (0-100, random-guess baseline mapped to 0); the aggregate used by the leaderboard is their mean.

## Reproduce (about 80 min if the steps run one after the other; measured wall times per step, 4 processes unless stated; independent steps can run in parallel)
```
cd code
python fetch_helm.py ../raw/helm                    # ~11 MB download (1 min)
# place contents.parquet (OLB) at ../raw/olb/contents.parquet
python prepare_data.py ../raw ../data/processed     # writes data/processed/*.csv (seconds)
python tests.py 150; python tests_quad.py 150       # solver cross-checks vs brute force / LP / SLSQP (1 min each)
# main sweep: one command per (dataset, ceiling); rules and top-N are arguments.  Incremental and resumable (results/parts/).
python run_main.py helm 100  ../results 4 all 79                    # ~2 min each for ceilings 100, best
python run_main.py helm best ../results 4 all 79
for cap in 100 best g99 gmax; do                                    # OLB: 4 ceilings; targets = top-40 of each rule's ranking
  python run_main.py olb $cap ../results 1 mean,zmean,geo,min,median 40 mean:30     # + the top-30 of the mean ranking (common target set)
  for r in borda wins condorcet; do python run_main.py olb $cap ../results 2 $r 40 mean:30; done   # condorcet is the slowest (~8 min)
done
python merge.py ../results                                          # parts -> results/main_*.csv, frontier_*.csv, summary/coverage.csv
for cap in 100 best; do python run_quad.py helm $cap ../results 4; done   # squared-cost model (1 min each)
for cap in 100 best g99 gmax; do python run_quad.py olb $cap ../results 3; done
python run_noise.py ../results 4 100                # binomial score noise, HELM (a few min)
python run_scaling.py ../results 4 20                # random task subsets, m = 3..57 (1 min)
python run_null.py helm ../results 4 20; python run_null.py olb ../results 4 20     # independence null (10 min / 5 min)
for cap in 100 best g99 gmax; do python run_plans.py olb $cap ../results 2; done; python run_plans.py helm 100 ../results 3   # per-task plan levels (E7; ~10 min)
python aggregate.py ../results; python analyze.py ../results         # summary tables (1 min)
python failure_cases.py ../results; python frontier_flatness.py ../results   # E8 and frontier-flatness tables (seconds)
```
Ceilings: `100` (every task can reach 100), `best` (the best score any model has on that task), `g99` / `gmax` (OLB only: the
target's score plus the 99th percentile / the maximum observed gain of a fine-tuned / chat / continued-pretrained model over its
listed base model on that task, 550 such pairs; `results/summary/olb_gain_limits.csv`).
Every reported plan is re-verified by recomputing the leaderboard (`core.verify`; the sweep aborts otherwise).

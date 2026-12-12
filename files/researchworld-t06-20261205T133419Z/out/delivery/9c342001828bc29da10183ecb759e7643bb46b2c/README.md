# experiment-repo: flip budgets of pairwise-comparison leaderboards

Code (`code/`), per-case results (`results/`, CSV files tracked with Git LFS) and the account of what was run.
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1 (`requirements.txt`).
All runs are CPU-only; solver and analysis code is deterministic given the seed (no GPU, no network after the data are downloaded).

## Data (raw files stay out of the repository; directory `FLIP_DATA`, default `/hutian/data`)
| file in `FLIP_DATA` | source | pinned version | sha256 |
|---|---|---|---|
| `arena55k.csv` | `lmarena-ai/arena-human-preference-55k` `train.csv` | HF commit `18c298340948c0e7f7727399fd459cca6ce0ca6f` | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| `a140k/train-0000{0..6}-of-00007.parquet` | `lmarena-ai/arena-human-preference-140k` | HF commit `6322995ab34d7c2693e3f47dd13fa5caa0789a74` | (7 files, not hashed here) |
| `mt_human.parquet` | `lmsys/mt_bench_human_judgments` `human-*.parquet` | HF commit `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769` |
| `mt_gpt4.parquet` | same dataset, `gpt4_pair-*.parquet` | same commit | `57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71` |
| `nbaallelo.csv` | `fivethirtyeight/data` `nba-elo/nbaallelo.csv` | GitHub commit `4c1ff5e3aef1816ae04af63218015066e186c147` | `d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc` |
| `potsawee/train.single-turn.json`, `potsawee/judges/<judge>.jsonl` | `potsawee/chatbot-arena-llm-judges` (E6a-ii: 17 LLM-judge label sets on Arena-55k battles) | HF commit `638a7e3be3078e55d2eb0b789d34749747822c49` | (not hashed here; the dataset declares no licence, so the raw files are not redistributed; the delivered results hold only counts and derived statistics) |


Not used: WebDev Arena (its licence needs an agreement we cannot give).

## Model, claims, flip budget (code in `code/fliplib`)
* `bt.py`: Bradley-Terry fit by Newton on aggregated cell counts (group = ordered/unordered model pair, outcome win/loss/tie), ridge `lam/2 ||theta||^2` with `lam=0.1`, ties = half a win, unpenalised home-advantage term for NBA.
* `claims.py`: claim set true on the full data (`top1`, `topk` k in 3,5,10, `adj` for rank i vs i+1, i<=9, every `pair` A above B), cluster bootstrap of margins (z, p_boot).
* `flip.py`: adversary moves on cells (`remove` a vote / `flip` relabel to either other outcome) and the solvers: one-shot influence, iterative influence + exact refit, Frank-Wolfe relaxation + rounding, random-supporting baseline. Every witness is re-verified by a refit from beta=0 (`verified`). `k*` is a verified witness, i.e. an upper bound, except on the small designs of `e1_bruteforce` where exhaustive enumeration certifies it.
* `inject.py`: injection adversaries (E9). `registry.py`/`data.py`: named subsets (`arena140k:en`, `mt_human:cat=math`, `nba:1990-1990`, `+notie`). `meta.py`: revision and snapshot hash written in every result row.

## Reproduce
```
pip install -r requirements.txt
export PYTHONPATH=code FLIP_DATA=/path/to/data FLIP_REV=$(git rev-parse --short=12 HEAD)
python3 code/tests/test_fliplib.py > results/tests.log  # validity tests (their log: results/tests.log); ~10 s
python3 code/scripts/make_votes_cache.py votes_cache     # optional: pickled vote tables (FLIP_CACHE, default votes_cache)
python3 code/scripts/payloads.py                         # prints `name<TAB>command` for every job of the grids
python3 code/scripts/payloads.py <name>                  # runs one job from the repository root
python3 code/analysis/aggregate_e2.py                    # -> results/tables/{e2_claims,e1_solvers,f3_first_order}.csv
python3 code/analysis/e4_predictors.py                   # -> f6_predictors, e4_models
python3 code/analysis/e5_summary.py                      # -> f4_calibration, f4_k50
python3 code/analysis/e678_summary.py                    # -> f5_*, e6_*, e6a_*, e8_*
python3 code/scripts/payloads.py e10_arena55k          # E10 light-tailed reference, per-claim files in results/e10/ (also e10_arena140k, e10_mt, e10_nba_*)
python3 code/analysis/e10_summary.py                      # -> tables/e10_claims, e10_light_tail
python3 code/analysis/e2b_coverage.py                     # -> tables/e2b_coverage (per-design coverage of the k* bootstrap interval)
python3 code/scripts/payloads.py e1_certify_mt_human_remove   # certified lower bounds (MT-Bench designs): results/e1_certify/
```
Jobs were run on KAUST Ibex CPU nodes (one job per group below) and on the local host; every job writes its own result file, so the
grid can be run in any order. Measured sequential run time (CPU-seconds, sum over the jobs of the delivered results):
E2 Arena-55k 1260 s (2 jobs, <= 691 s each), Arena-140k 2494 s (6 jobs), MT-Bench 122 s (44 runs), NBA 13614 s (138 runs, <= 324 s each);
E2b 6353 s; E6 1292 s; E7 3178 s; E8 (big datasets) about 560 s; E6a 684 s; E1 16 s. E5 and E9 timings are in `logs/`.
The analysis scripts take about 10 s each except `e5_summary.py` (about 2 min). Total about 8 CPU-hours.

## Seeds
`--seed 0` everywhere unless a script says otherwise: bootstrap seeds are `seed+1` (cluster) and `seed+2` (iid), subsampling seeds are a
hash of (dataset, fraction or n, repetition), random-removal and label-noise draws use a stream per (dataset, k or p). Solver steps are deterministic.

## Figures and tables
Figure/table to script: `figures/README.md` in the repository of `figtab-repo`. The files each figure reads are listed in `results/README.md`.

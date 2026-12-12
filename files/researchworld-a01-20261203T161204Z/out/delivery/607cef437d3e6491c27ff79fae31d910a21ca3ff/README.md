# Targeted investment to top a multi-task leaderboard

Code, per-case results and paper for: *what targeted investment makes a model first on a public multi-task leaderboard, and how does it depend on the aggregation rule?*
Paper: `paper/main.tex` (NeurIPS 2026 template, `paper/refs.bib`, checklist in `paper/checklist.tex`).

## Layout
| path | content |
|---|---|
| `code/lbinvest/` | `rules.py` (7 rules + order statistics), `solve.py` (exact minimum breadth/volume/cost: closed forms, water-filling, MILP for Borda/plurality/Copeland), `boards.py` (board loaders), `common.py` |
| `code/scripts/` | one script per experiment (below), `analyze.py` (figures/tables/`results/summary.json`), `verify_plans.py` |
| `code/tests/test_solvers.py` | brute-force verification of all solvers (`python -m pytest -q code/tests`, about 2 min) |
| `code/fetch_helm.py`, `code/fetch_oll.py` | download the pinned public data |
| `code/run_all.sh` | reruns everything: `bash code/run_all.sh DATA_DIR [PROCS]` |
| `results/` | per-case CSVs (one row per target x rule [x draw/cell]) and `summary.json` (every number quoted in the paper) |
| `data/` | SHA-256 manifests of the data used (data themselves are public and fetched, not stored) |

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1 (HiGHS MILP, `scipy.optimize.milp`), pandas 3.0.6, matplotlib 3.11.2, pyarrow 26.0.0 (`requirements.txt`); TeX Live for the paper. CPU only; no GPU, no network after the fetch.

## Data (pinned) and licences
1. HELM MMLU release **v1.13.0** (2025-01-10): `python code/fetch_helm.py DATA/helm/v1.13.0` (from `gs://crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/`; 303 files, about 11 MB; checksums `data/helm_v1.13.0.MANIFEST.sha256`). Board: exact match, 79 models x 57 subjects (complete).
2. Open LLM Leaderboard `contents` @ `9c09a7cae43334062a82cb164f2ef255013dafa2` (2025-03-20) and `results` @ `aa81ecc38fdc5708254b833923368970efdf5ef5` (2025-03-15): `python code/fetch_oll.py DATA/oll/v2` (checksums `data/oll.MANIFEST.sha256`). `contents.parquet` has 4576 rows; after dropping flagged models and duplicates 4496 models remain; boards use the top 200 by arithmetic mean.
3. Licences: none is declared for the HELM score tables or the OLL datasets (HELM code is Apache-2.0; the OLL `contents` table has a per-model "Hub License" column). We use only aggregated public scores and redistribute no raw data; only derived result tables and checksums are in this repository.
4. Set `LB_DATA=DATA` (default `/hutian/data`).

## Experiments, scripts and what they produce
| step | script (args) | output in `results/` | paper |
|---|---|---|---|
| E1 requirements | `e1_requirements.py --board {helm,oll39,oll6,oll6_raw} --delta d [--topn N --max-rank R]` | `e1_*.csv` | Table 3, Fig. 1, Fig. 4 (E2), Tables 5-6 (appendix), Table 4 (variants) |
| E3 scaling / task bootstrap | `e3_scaling.py --board B --sizes ... --draws 10 --boot 20` (seed 2026) | `e3_*.csv` | Fig. 1 (bootstrap intervals), Fig. 2 |
| E4 cost curves | `e4_cost.py --board B` (p in 1,1.5,2,3; lambda in 0,1,5,20) | `e4_*.csv` | Fig. 3 |
| E5 noise | `e5_noise.py --board B --draws 30` (seed 2026) | `e5_noise_*.csv` | Table 7 (appendix) |
| E5 ceilings, normalisation, competitor set | `e1_requirements.py` variants (see `run_all.sh`) | `e1_*_d0/d5/d100`, `e1_oll6_raw_d1`, `e1_oll6_top{20,50,1000}_d1` | Table 4 |
| E6 heuristics | `e6_heuristics.py --board B` (20 random orders, seeds fixed per target) | `e6_*.csv` | Table 8 (appendix) |
| verification | `verify_plans.py`, `pytest code/tests` | `verify_*.csv` | App. C |
| figures/tables | `analyze.py e1 e3 e4 e5 e6` | `summary.json`, `paper/figs/*.pdf`, `paper/tables/*.tex` | all |

Randomness: task subsets/bootstraps (E3, seed 2026 plus size/draw offsets), noise (E5, seed 2026 plus draw offset), random heuristic orders (E6, per-target seed); bootstrap intervals in `analyze.py` use `default_rng(0)`. Everything else (solvers) is deterministic.

## Runtimes (4 processes, one host; measured wall time)
See Appendix of the paper ("Compute") and `results/runtimes.json`.

## Forbidden-source rule
The objective forbids searching for or reading the published paper on this question and anything citing it. No such page was knowingly opened; no accidental encounter occurred. Literature was searched only for adjacent topics (bribery/manipulation in social choice, benchmark component papers).

## Reproduce the paper
`bash code/run_all.sh DATA 4 && cd paper && latexmk -pdf main.tex`

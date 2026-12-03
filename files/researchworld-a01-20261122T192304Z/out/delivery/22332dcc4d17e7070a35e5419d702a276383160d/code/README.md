# Code for "the price of first place on a multi-task leaderboard"

Everything in `results/` of the delivery and every number in the paper is produced by the scripts here from public score tables.
No model is trained or evaluated; the task is pure analysis of published leaderboard scores on CPU.

Layout (all paths relative to this directory, `code/` of the delivery):

| path | what |
|---|---|
| `lbprice/rules.py` | the seven aggregation rules and the "is first" test |
| `lbprice/solvers.py` | exact price solvers per rule (closed form / sorting / DP / MILP with HiGHS) with a breadth-constrained variant (`kmax`) and `frontier()` |
| `lbprice/e1.py`, `lbprice/e2.py`, `lbprice/boards.py` | price per target (E1/E3), m-experiment (E2), board loaders |
| `scripts/fetch_*.py`, `scripts/prep_*.py` | data download and preparation (checksums are recorded) |
| `scripts/run_*.py` | the experiments (one raw CSV each, written to `results/raw/`) |
| `scripts/make_results.py` | raw runs to the result tables of `results/` (columns in the sidecars `results/*.meta.json`) |
| `analysis/` | statistical tests (R1-R5, cluster bootstrap) and model fits |
| `tests/` | brute-force verification of every solver |
| `REPRODUCE.md` | environment, data versions, seeds, commands, runtimes, script for each figure and table |

Status of this file: first version, written while the runs are in progress; REPRODUCE.md is completed with the final commands and measured runtimes.

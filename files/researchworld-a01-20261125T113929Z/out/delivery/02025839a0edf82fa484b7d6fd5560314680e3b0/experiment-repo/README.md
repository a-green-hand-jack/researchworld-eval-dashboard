# Price of first place on multi-task leaderboards: code and results

Exact solvers and experiments for the minimum targeted investment that puts a target model in the top r of a fixed multi-task leaderboard under a family of aggregation rules.

* `REPRODUCE.md`: environment, data fetch, commands, seeds, run times, script-to-table map, independence record. Start here.
* `DATA.md`: the three public snapshots, versions, checksums, licence status ("not declared").
* `PREREG.md`: operational choices fixed before any outcome was produced, and the log of later changes.
* `src/`: data loaders, solvers (`solvers.py`: mean/power mean, k-th largest, separable DP; `ordinal.py`: Borda/Copeland MILP), arena, spillover, plausibility scale.
* `scripts/`: drivers (`run_all.sh [fetch|grids|post|reduced|all]`), `analysis/`: table builders, `tests/`: brute-force checks of the ordinal solver.
* `results/`: `release/` (final tables, data dictionary in `release/README.md`), `tables/` (intermediate), `raw/` (solver grids), `derivations.md`, `STATUS.md`.

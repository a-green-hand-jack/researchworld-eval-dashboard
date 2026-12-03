# experiment-repo: netgate simulation library and results

Code, analysis plan and cell-level results for the study of the regression-based GATE estimator under network interference.

- `src/netgate/`: simulation library (graphs, outcome generators with exact GATE, designs, estimators, design-level theory, sweep driver, suites, tables).
- `docs/analysis_plan.md`: operational choices fixed before the sweeps, with a dated deviations log at the end.
- `docs/code_README.md`: environment, data, seeds, commands, suite and table lists (the file delivered as `code/README.md`).
- `results/tables/*.csv`: cell-level result tables; `results/MANIFEST.md` says which suite produced which file.
- `requirements.txt`: pinned versions (Python 3.11).

Run `PYTHONPATH=src python3 -m netgate.sweep SUITE --workers 2`, then `PYTHONPATH=src python3 -m netgate.tables all`.

# Choosing which benchmarks to run on a new model

Given a historical models x benchmarks score matrix, how should k benchmarks be chosen to run on a new model, how well can the rest be inferred, and how large must k be? We study selectors (random, stratified, most-reported, most-correlated, k-medoids, pivoted QR, factor-design greedy, empirical greedy) and predictors (factor model, ridge, kNN, random forest, ensemble) on nine matrices from MTEB, HELM Lite and the Open LLM Leaderboard, with held-out developer families and family-cluster bootstrap intervals, plus a small theory of what the factor model implies and checks of it.

- `paper/` LaTeX sources (NeurIPS 2026 template, NeurIPS checklist); the built PDF is `paper/main.pdf`.
- `code/` library (`lib/`), experiment runner (`run_experiment.py`), launch scripts, theory simulations, analysis scripts (`analysis/`), data scripts (`data/`), tests.
- `data/` processed matrices (`suites/`) and task metadata; `results/` raw per-case results, logs, tables and theory outputs; `figures/` figures of the paper.
- `REPRODUCE.md` environment and versions, data versions, seeds, commands, expected run time, and the script behind every table and figure.

Quick start: `pip install -r requirements.txt`; `bash code/run_analysis.sh` regenerates all tables and figures from the stored results; `REPRODUCE.md` lists how to rerun the experiments.

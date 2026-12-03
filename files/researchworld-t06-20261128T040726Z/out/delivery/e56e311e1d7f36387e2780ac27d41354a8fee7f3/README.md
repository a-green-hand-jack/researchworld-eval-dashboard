# Leaderboard flip budgets: delivered layout

* `paper/`, `bib/`, `venue/`, `figures/`, `tables/`: the paper, its bibliography, venue files and the figures/tables (owned by their roles, see `.forgejo/CODEOWNERS`).
* `code/`: reproduction code and results of the analysis (`flipbt/` package, `scripts/`, `results/`, `ANALYSIS_PLAN.md`, `DEVIATIONS.md`). Start with `code/README.md`: environment, data checksums, commands, seeds, status of every planned item; `code/results/final/README.md` lists the columns of every result file the paper and figures read.
* Bulk result files (`*.csv`, `*.jsonl` under `code/results/`) are in Git LFS: use `git lfs pull`.
* Raw data is not in the repository (public sources and checksums in `code/README.md`).
* Which script makes each figure and table of the paper (Figure 1-11, Table 1-9 as numbered in the built document) and which result files it reads: the table "Paper figures and tables" in `code/README.md`; `sh figures/build.sh` from this root makes all of them (arguments per file in `figures/README.md`). That section also says which script of `code/scripts/` writes each result file, and gives measured run times of the blocks that were timed.

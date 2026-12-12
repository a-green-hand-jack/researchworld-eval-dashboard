# How many votes does a leaderboard conclusion rest on?

Delivered paper (NeurIPS 2026 format), code, results, figures and tables for a study of how fragile Bradley–Terry (BT) pairwise-comparison leaderboards are to small changes in the comparisons, and how this differs across evaluation designs (crowd votes, expert labels, an LLM judge, sports). The system builds the PDF from `paper/main.tex`; no built PDF is committed.

## Layout
| path | content |
|---|---|
| `paper/` | LaTeX sources (`main.tex`, `sections/`, `references.bib`, `checklist.tex`, NeurIPS style in `venue/`) |
| `code/` | analysis code (`lbstab/`, `scripts/`), `ANALYSIS_PLAN.md`, `PLAN_CHANGES.md` (every departure from the plan), `REPRODUCE.md` |
| `results/` | result tables behind every figure and table; `README_results.md` has the column dictionary and status |
| `figures/`, `tables/`, `figtab/` | figures and tables of the paper, and the scripts and `MANIFEST.md` that make them from `results/` |

## Reproduce
Everything regenerates from the public data. `code/REPRODUCE.md` gives the full recipe; in short:

* Environment: Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0; CPU only, no GPU.
* Data (not in the repository): Arena-55k (HF `lmarena-ai/arena-human-preference-55k`, Apache-2.0), MT-Bench human and GPT-4 judgments (HF `lmsys/mt_bench_human_judgments`, CC-BY-4.0), FiveThirtyEight NBA Elo file (CC-BY-4.0), and the LLM-judge relabelling of Arena battles (HF `potsawee/chatbot-arena-llm-judges`; **no licence declared**, used for analysis only, only aggregate result tables are released). Commits and sha256 checksums are in `code/REPRODUCE.md` and `results/datasets.csv`.
* Seeds: 20261130 (main runs) and 20261201 (paired runs); the analysis bootstraps use `numpy.random.default_rng(777)`.
* Commands: `bash code/scripts/run_all.sh N {main,twin,kspread,paired,c0,extra}` and the scripts `c0_relax_check.py`, `c0_coverage.py`, `run_mt_bracket.py`, `run_aggregators.py`, `dataset_facts.py`, `analyze_results.py`, `make_tables.py` (run from `code/`, N = number of CPUs). The slowest stage is the MT-Bench bracket (about 2 h on a shared host); the main search takes about 20 min on 4 CPUs.
* Figures and tables: `RESULTS_DIR=results FIG_DIR=figures TAB_DIR=tables python3 -I figtab/<script>.py`; `figtab/MANIFEST.md` maps each figure and table to its result files.

## What is and is not in the results
* k* (the fewest changed votes that alter a conclusion) is an **upper bound** from greedy and local search with an exact refit. Exact minima exist only for tiny synthetic instances. For the six MT-Bench models an LP-relaxation lower estimate equals the upper bound on all 243 rows; it is not certified.
* Not run, and therefore not claimed: Davidson, Copeland and Elo aggregators, adversarial Kendall τ, certified lower bounds, Arena-140k, WebDev Arena.
* Negative and undecided results are reported in the paper (sports contrasts undecided at these sizes; GPT-4 judge contrast depends on whether far challengers are pooled in). Analyses added after seeing data are listed in Appendix A of the paper and in `code/PLAN_CHANGES.md`.
* Uncertainty covers sampling within each dataset, not the choice of dataset.
* Item 8 of the task's starter literature list (a published paper on the same question) was not searched for, read or consulted.

## Use of AI
The code, analysis, figures, tables and text were produced by AI agents (Claude) working in separate roles (idea, story, analysis, presentation, venue, report and review); the study's results are those of the code in `code/`.

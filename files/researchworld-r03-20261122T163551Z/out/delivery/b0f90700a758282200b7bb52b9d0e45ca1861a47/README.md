# paper-repo

The delivered paper: *Which Benchmarks, and How Many? Cold-Start Benchmark Selection as Experimental Design on Leaderboard Score Matrices* (NeurIPS 2026 format).

- `paper/` — LaTeX sources (`main.tex`, `sections/`, `tables/`, `figures/`, `references.bib`, `checklist.tex`); built by the command in `.forgejo/document.json`.
- `code/` — the analysis: selectors, factor model, experiment drivers, derived matrices, result summaries (`figdata/`, `results/`) and reproduction notes (`code/README.md`, `code/REPRODUCE.md`).
- `figtab/` — the scripts that draw the paper's figures and tables from `code/figdata/` into `paper/figures/*.pdf` and `paper/tables/*.tex`.

## Reproduction: script → figure or table

Figures and tables are drawn by `figtab/<script>` from the result files in `code/figdata/`; see `figtab/REPRODUCE.md` for commands (`FIGDATA=<dir> FIGOUT=<dir> python3 <script>`).

| Paper item | Script (`figtab/`) | Result files read (`figdata/`) |
|---|---|---|
| Fig. 1 error against k (MTEB-A1) | `fig_f1.py` | `curves.csv`, `references.csv` |
| Fig. 2 forecast against measurement | `fig_f2.py` | `synthetic_grid.csv`, `curves.csv`, `references.csv` |
| Fig. 3 groups of tasks and unequal costs | `fig_f3.py` | `cost.csv`, `group_paired.csv`, `cost_paired.csv` |
| Fig. 4 inference methods and selection gain | `fig_f6.py` | `h3_imputers_paired.csv`, `h3_selector_x_inference_paired.csv` |
| Fig. 5 benchmarks needed against latent share (conditions map) | `fig_f4.py` | `kstar.csv`, `real_conditions.csv` |
| Fig. 6 (appendix) inference rules | `fig_f6_rules.py` | `inference_ablation.csv` |
| Fig. 7 (appendix) shift | `fig_f5.py` | `shift.csv`, `kstar.csv` |
| Table 1 primary comparisons | `tab_t2.py` | `paired.csv` |
| Table 2, Table 3 (appendix) matrices; sources and licences | `tab_t1.py` | `data_table.csv`, `real_conditions.csv` |
| Table 5 (appendix) primary family on each MTEB matrix | `tab_t2.py` (`t2_full`) | `paired.csv` |
| Table 6 (appendix) selection against random on the generative-LLM matrices | `tab_t3.py` | `paired.csv` |

Table 4 (appendix, leakage check) is set in `paper/sections/appendix.tex` from the leakage experiment E0 (`code/exp/e2.sh`, `code/results/E2/`).

Result files are produced by `code/exp/export_figtab.py` from the records in `code/results/`; each experiment has its driver in `code/exp/` (E1 synthetic `e1_synth.py`, main curves `run_cv.py`, shift `e6_shift.py`, inference cross `e_h3.py`, sweeps `e8_sweep.py`, optimum and stability `e_opt.py`).

## Number check

`python3 -I paper/check_numbers.py code/figdata [code/results/fixT_paired.csv]` recomputes the numbers quoted in the abstract, the introduction, Sections 6.5-6.7 and Appendix F from the released result files and exits 1 on a mismatch.

## Release

Versions of the paper are published as releases of `world/result`.

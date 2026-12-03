# Width and delayed generalization (grokking) on modular arithmetic — code, results, paper

Paper: `paper/main.pdf` (LaTeX source `paper/main.tex` + `paper/sec_*.tex`, ICLR 2027 template, 9-page main text).
Design file with the pre-stated hypotheses, predictions and the dated amendments: `DESIGN.md`.

## Layout
```
DESIGN.md            hypotheses/predictions written before the main grids; Amendments 1-2 (read this to see what was pre-specified)
code/grok.py         data, models (1-layer transformer, embedding-MLP), AdamW training loop, T_train/T_val detection
code/experiments.py  the run grids e1..e5 (+ pilots); code/run_grid.py runs one grid with a process pool and resumes
code/analyse_e*.py   per-experiment analysis -> results/tables/*.csv        code/stats.py, common.py: helpers
code/make_numbers.py every number quoted in the paper -> paper/numbers.tex (macros)   (numbers_e*.py: parts of it)
code/make_tables.py  LaTeX tables -> paper/tab_*.tex     code/make_figures.py  figures -> figures/fig_*.pdf
code/test_model.py   unit tests (attention equivalence, data, determinism, parameter count, threshold detector)
results/*.jsonl      one line per training run (config, seeds, code revision, curves, T_train, T_val, wall-clock)
results/*.log        job logs;  results/tables/   analysis output;  results/pilot*.{jsonl,log}  exploratory pilots (not used in the paper)
run_all.sh           regenerates everything (runs, analyses, numbers, tables, figures, PDF)
```

## Environment
Python 3.11.2 (Debian), `python3 -m venv .venv`, then
`pip install torch numpy scipy matplotlib pandas --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple`
(versions used: torch 2.15.0+cpu, numpy 2.4.6, scipy 1.17.1, matplotlib 3.11.2, pandas 3.1.1; `pymupdf` 2.1 was used only to look at rendered figures).
LaTeX: pdfTeX 3.141592653-2.6-1.40.24 (TeX Live 2022) with `latexmk`; the ICLR 2027 style files (`iclr2027_conference.sty/.bst`, `fancyhdr`, `natbib`) are in `paper/`
(downloaded from the ICLR master template repository, folder `iclr2027`).
No GPU, no downloads, no third-party data. **The container has a 4-core CPU quota (cgroup) although `nproc` reports 40: use `--workers 4`.**

## Data
Synthetic and generated in memory: all `p^2` pairs `(a,b)` for a prime `p` (53 main, 97 in E4), label `(a+b) mod p` (or `a-b`, `a*b`, `a^2+ab+b^2`), random train/held-out split of the pairs.
There is no external dataset, so there is no data version to pin; the split is a function of the seed (`np.random.RandomState(split_seed).permutation(p*p)`).

## Seeds
`split_seed = crc32("split-p-n-rep") mod 2^31`, `init_seed = crc32("init-arch-d-n-rep[-op-layers]") mod 2^31` (`experiments.crc`).
The split does not depend on the width (paired design). Replicate indices: E1 0-3, E2 10-12, E4 20-22, E5 30-37. Training is full-batch and deterministic given the two seeds (test in `test_model.py`).

## Commands and measured run times
Run from the repository root. Wall-clock on the 4-core quota (other tenants were running on the host, so times fluctuate); "CPU h" = sum of per-run wall times (1 thread per run).

| step | command | runs | wall-clock | CPU h |
|---|---|---|---|---|
| unit tests | `python code/test_model.py` | | seconds | |
| E1 width x data | `python code/run_grid.py e1_width_data --workers 4` | 280 | 3.2 h (11 661 s) | 12.9 |
| E3 random-label capacity (re-run, see below) | `python code/run_grid.py e3_capacity --workers 4` | 120 | 0.7 h (2 602 s) | 2.9 |
| E2 lr x wd x width | `python code/run_grid.py e2_lr_wd --workers 4` | 114 | 1.2 h (4 494 s) | 5.0 |
| E4 scope checks | `python code/run_grid.py e4_scope --workers 4` | 150 | 3.8 h (13 619 s) | 15.0 |
| E5 replicates | `python code/run_grid.py e5_ref_replicates --workers 4` | 168 | 0.8 h (2 992 s) | 3.2 |
| analyses, numbers, tables, figures | see `run_all.sh` | | about 2 min | |
| paper | `cd paper && latexmk -pdf main.tex` | | seconds | |

Total: 832 reported runs, about 39 CPU hours (about 10 h wall-clock with 4 workers), plus 2.6 CPU hours for the discarded first E3. Longest single run 53 min (E4, `a^2+ab+b^2`, d=256, no generalization within 20 000 steps).
`bash run_all.sh` runs all of the above in the order in which the analyses depend on each other.
The jobs were launched (in the order E1, E3[first version], E2, E4, E5, E3[re-run]) by hand/`nohup`; `run_grid.py` skips configurations whose result is already in `results/<exp>.jsonl`.
All five result files carry code revision `grok-v2` (the only revision used for reported runs; `grok.py` was not changed after E1 started, `experiments.py` only had functions appended while jobs ran (running processes had already imported it); `experiments.py` gained an `eval_every <= 50` guard and the E3 spacing fix, which leaves the keys of all E1/E2/E4/E5 configs unchanged).

## Map: every figure, table and number -> script -> inputs
| item in the paper | produced by | inputs |
|---|---|---|
| Fig. 1 `figures/fig_width.pdf` | `make_figures.py` | `results/e1_width_data.jsonl` (via `tables/e1_cells.csv`), `tables/e5_pooled_runs.csv` |
| Fig. 2 `figures/fig_scaling.pdf` | `make_figures.py` | `results/e2_lr_wd.jsonl` |
| Fig. 3 `figures/fig_capacity.pdf` | `make_figures.py` | `tables/e3_fit_rates.csv`, `tables/e3_brackets.csv` (from `analyse_e3.py`) |
| Table 1 `paper/tab_e5_slopes.tex` | `make_tables.py` | `tables/e5_pooled_slopes.csv` (`analyse_e5.py`: E1 + E5 runs) |
| Table 2, 3 `tab_e2_reg.tex`, `tab_e2_scaling.tex` | `make_tables.py` | `tables/e2_regression*.csv`, `e2_scaling*.csv` (`analyse_e2.py`) |
| Table 4 `tab_e4.tex` | `make_tables.py` | `tables/e4_summary.csv` (`analyse_e4.py`) |
| Table 5 (scoreboard) | hand-written in `sec_discussion.tex`; every number in it is a macro | `paper/numbers.tex` |
| Appendix tables `tab_e1_cells`, `tab_e1_slopes`, `tab_e1_paired`, `tab_thr`, `tab_e3`, `tab_e3_brackets` | `make_tables.py` | `tables/e1_cells.csv`, `e1_slopes.csv`, `e1_paired_slopes.csv`, `e1_threshold_sensitivity.csv`, `e3_fit_rates.csv`, `e3_brackets.csv`, `e3_ratio_bounds.csv` (`analyse_e1.py`, `analyse_e1_extra.py`, `analyse_e3.py`) |
| all numbers in the text/abstract | `make_numbers.py` (+ `numbers_e2.py`, `numbers_e3.py`, `numbers_e4.py`, `numbers_e5.py`) -> `paper/numbers.tex` | `tables/*.csv`, `results/*.jsonl` |

## Statistics (what the intervals cover)
* E1/E5 slopes with t-intervals: per-split OLS slope of log10 T on log10 d (same split at every width), mean over independent splits, `t` interval; splits in which some width did not generalize are dropped (counts reported).
* Bootstrap slopes (E1 per fraction, E2 tables, E4): 4000 percentile-bootstrap resamples of the runs *within each width independently* (ignores the pairing across widths; conservative for slopes). E2 regression: resampling runs within (d, lr, wd) cells.
* Censored runs (no `T_val` within the cap) are never imputed except in one explicitly labelled sensitivity check in E2 (imputed at the cap, a lower bound). No multiplicity correction is applied.

## What was pre-specified and what was not
See `DESIGN.md` (P1-P4 before E1; Q1-Q3 after E1 and before E2; Amendment 2 lists E4/E5 and the two post-hoc analyses). The file has no independent timestamp.

## Pilots and discarded work
`results/superseded/e3_capacity_evalevery100.{jsonl,log}`: the first E3 (120 runs). It used `eval_every=100`, which the threshold detector (needs >= 3 evaluations in a 100-step window) cannot score after step 1000, so fits were missed (20 of 96 runs scored "never fit" had final train accuracy >= .99). An independent review found this; everything based on it was discarded and E3 was re-run with `eval_every=50`. It is kept only for transparency and is not read by any script.
`results/pilot1_oldcode.jsonl` (18 runs, code `grok-v1`, stopped) and `results/pilot2.jsonl` (32 runs): exploratory, used to pick p, step cap and grid; not used in any table or figure (see paper Appendix B).
A first launch of pilot 2 with 28 processes was discarded after finding the 4-core cgroup quota. Pilot 1's softmax implementation was slow on CPU for tiny tensors and was replaced (tested against PyTorch attention).

## Statement on the restricted material
The task forbids reading the paper that studied this research question and anything citing/discussing it. We did not search for it. Literature checks were exact-title searches for papers we already knew
(starter list plus Gromov 2023, Zhong et al. 2023, Chughtai et al. 2023, Liu et al. 2022, Chizat et al. 2019, Yang & Hu 2021, Yang et al. 2022). The search tool also listed titles with short abstract snippets (about 300 characters) of unrelated papers
(e.g. "Grokking Modular Polynomials", "Emergence in non-neural models: grokking modular arithmetic via average gradient outer product", "Towards Empirical Interpretation of Internal Circuits and Properties in Grokked Transformers on Modular Polynomials", "[Re] Towards Understanding Grokking", "The complexity dynamics of grokking");
none of them is about model size and delayed generalization, nothing beyond those snippets was read, and none is cited or used.

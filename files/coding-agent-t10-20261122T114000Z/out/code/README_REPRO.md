# Reproduction notes

Paper: `paper/main.pdf` (LaTeX source `paper/main.tex`, NeurIPS 2026 template `paper/neurips_2026.sty`, checklist filled in `paper/checklist_filled.tex`).
Design record (hypotheses/decision rules fixed before the grids, addenda A-G with every change, bug and deviation): `DESIGN.md` (git history: `git log`).

## Environment
* Python 3.11.2 in a venv (`python3 -m venv --system-site-packages venv`); packages: `requirements.txt` (key: numpy 2.4.6, scipy 1.17.1,
  pandas 3.1.1, scikit-learn 1.9.1, matplotlib 3.11.2, ppi-python 0.2.3, gdown 6.5.2).  CPU only.  LaTeX: TeX Live pdflatex/latexmk.
* The host reports 40 cores but a cgroup quota of 4 CPUs (`/sys/fs/cgroup/cpu.max`); all grids were run with 4 workers.
  Always export `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1` for ad-hoc runs (oversubscription made small linear algebra 100x slower).
  `run_grid.py` sets them itself before importing numpy.

## Data
`python -I code/get_data.py data` downloads the nine `ppi-python` v0.2.3 example data sets (`ppi_py.datasets.load_dataset`, Google Drive via gdown) to `data/`
(about 48 MB).  The repository states no separate licence for the `.npz` files (the package is MIT); we do not redistribute them.
Used: galaxies, forest, alphafold, gene_expression, census_income, census_healthcare, census_education, plankton, ballots.
The seven pool data sets are treated as the population; `logit` variants are computed on the fly from `Yhat` (`code/samplers.py`).

### SHA-256 of the downloaded data files (ppi-python v0.2.3 example data)
```
93f680d2f0d48844b96c4495efec1a3a84e8dd572ba3f17c4f07401ad20534f9  alphafold.npz
ef5346edb54acaf021506f41539050c27f19f10fb1380341055aa5bc58f9cb77  ballots.npz
6a7c4c530b267d7ad3ebbdf99312ab7e1b57c9d41080b379cb7a7a22942ae4f0  census_education.npz
86b01e52488e0415c04ad0c817ebceacb20903eb3dbf419548b89559d544e535  census_healthcare.npz
07db91fc27b7275763e9071768ed8125ec44640dcd49b9be6bae3e2335afcfb4  census_income.npz
9708f3be14850a55d03f88dad235c87b4a3b6c6e8cb81173cc580de8f7386ade  forest.npz
7be1d40a049f524fc51e150281541359a47c5eca80343dfac5b1c457fd7eae99  galaxies.npz
72565d2d88ed6a16331b3423da5dee036e97f2220fad054eb139ced1942e3303  gene_expression.npz
b6e44b67805bd0f5df8e71a6ca5b1436e8bd6756a79de1c365de0e24788b00a1  plankton.npz
```

## Commands (from the repository root; each in the venv) and approximate wall time on the 4-core quota
```
python -I code/test_lib.py                       # unit tests vs ppi_py, ~10 s
python -I code/test_edge.py                      # edge cases (binary f), ~20 s
python -I code/population_quantities.py results/population.json     # ~2 min
python -I code/run_grid.py real      --R 2000 --workers 4          # 83 cells, 1.9 h measured (seeds: base 20261122)
python -I code/run_grid.py synth     --R 2000 --workers 4          # 71 cells, 1.9 h measured
python -I code/run_grid.py protocol  --R 1000 --workers 4 --out results/protocol   # 18 cells, ~17 min
python -I code/run_grid.py followup  --R 2000 --workers 4 --seed 20261123          # 154 cells, ~35 min (post hoc, DESIGN addenda E/F)
python -I code/ballots_application.py results/ballots.json
python -I code/summarize.py results/real results/synth results/protocol results/followup results/summary
python -I code/evaluate_hypotheses.py results/summary results/hypotheses.json       # H1-H9 (DESIGN.md rules)
python -I code/evaluate_followup.py  results/summary results/followup_hypotheses.json   # H10-H13
python -I code/make_assets.py                    # all tables/figures/number macros -> paper/generated/
python -I code/make_checklist.py                 # checklist
cd paper && latexmk -pdf main.tex
```
`results/followup_v1/` (first, 119-cell follow-up run) is kept only to verify that the extended re-run reproduces it exactly.
Per-trial outputs (`theta`, `lo`, `hi` per method) are `results/<grid>/<cell>.npz`; summaries are `results/summary/*.csv`.

## Randomness
Every trial uses `SeedSequence([base_seed, crc32(cell_id), trial])` split into a data stream and an algorithm stream (fold assignment); results are independent of worker count.
New trials re-draw the labelled sample, the unlabelled sample and the cross-fitting folds.  The pools themselves are fixed.

## Which script makes which table / figure (numbering of the final PDF)
| item in paper | file in `paper/generated/` | script |
|---|---|---|
| Table 1 (real tasks, n=2000) | `tab_real2000.tex` | `code/make_assets.py` |
| Table 2 (small n) | `tab_small_n.tex` | `code/make_assets.py` |
| Table 3 (LS-PPI follow-up) | `tab_ls.tex` | `code/make_assets.py` |
| Table 4 (side features) | `tab_sidefeat.tex` | `code/make_assets.py` |
| Table 5 (shift) | `tab_shift.tex` | `code/make_assets.py` |
| Table 6 (registered checks) and appendix details | `tab_hyp.tex`, `tab_hypdetail.tex` | `code/make_assets.py` (+ `evaluate_hypotheses.py`, `evaluate_followup.py`) |
| Appendix Tables 7-12 (parameters, n=500, kurtosis check, protocol, ballots, timing) | `tab_params.tex`, `tab_real500.tex`, `tab_kurt.tex`, `tab_protocol.tex`, `tab_ballots.tex`, `tab_timing.tex` | `code/make_assets.py` |
| Figures 1-3 | `fig_q_vs_n.pdf`, `fig_theory.pdf`, `fig_coverage.pdf` | `code/make_assets.py` |
| every number in the text | `numbers.tex` | `code/make_assets.py`; independently re-checked by `code/check_claims.py` |
| population R^2, rho^2, eta^2 | `results/population.json` | `code/population_quantities.py` |
| checklist | `paper/checklist_filled.tex` | `code/make_checklist.py` |

`python -I code/check_claims.py` recomputes the key quoted numbers from the per-trial npz files and fails on a mismatch (last run: no mismatches).

## Status of the experiments (honest accounting)
* Main grids `real` (83 cells) and `synth` (71 cells): complete, R = 2000.  (Planned R = 4000 was cut to 2000 for compute; `DESIGN.md` addendum B.)
* A first `real` run crashed on a bug in `bin_features` (rare binary predictor) and was discarded and restarted from scratch (addendum D).
* `protocol` (appendix, R = 1000, 18 cells): complete.
* `followup` (post hoc LS-PPI): 154 cells, R = 2000, fresh seed; H10-H13 evaluated; H11 refuted and H12 refuted by its literal rule (see paper, Appendix B and DESIGN.md addendum G).
* Not done: regression/quantile targets, other data sets (Wine, California housing, folktables), additional predictors.

## Forbidden-content statement
No page about, citing or discussing the prohibited paper was searched for or read.  Literature searches performed: titles of two classical
statistics papers (Zhang-Brown-Cai semi-supervised means; Lin regression adjustment) via the literature search tool, and a web search for the NeurIPS template (service unavailable); template and data downloaded directly from neurips.cc and the ppi-python loader.

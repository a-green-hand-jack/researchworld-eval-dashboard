# Regression-based GATE estimation under network interference — code and reproduction notes

Paper: `paper/main.pdf` (LaTeX source `paper/main.tex`, NeurIPS 2026 template). All numbers, tables and figures of the
paper are generated from the files in `results/` by the scripts in `analysis/` (map at the end).

## Environment
* Linux, Python 3.11.2, 4 CPU cores available (cgroup quota; the host shows 40), no GPU used.
* `python3 -m venv venv && venv/bin/pip install numpy scipy networkx pandas matplotlib scikit-learn numba pyarrow`
  Versions used: numpy 2.4.6, scipy 1.17.1, networkx 3.6.1, pandas 3.1.1, matplotlib 3.11.2, scikit-learn 1.9.1,
  pyarrow 26.0.1 (numba 0.68.1 is installed but not used).
* LaTeX: pdflatex + bibtex (TeX Live), template `neurips_2026.sty` from
  https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip

## Data (public graphs only; nothing else is needed)
```
mkdir -p data/stanford3 data/egofb
curl -O --output-dir data/stanford3 https://nrvis.com/download/data/socfb/socfb-Stanford3.zip   # sha256 b1221e41...8720d
(cd data/stanford3 && unzip socfb-Stanford3.zip)                                                  # -> socfb-Stanford3.mtx
curl -O --output-dir data/egofb https://snap.stanford.edu/data/facebook_combined.txt.gz           # sha256 125e84db...35d7
```
Both archives were downloaded on 2026-11-22 and matched the sha256 values given in `data.md`
(Stanford3 zip 1,649,740 bytes; ego-Facebook 218,576 bytes). Licence/citation: Stanford3 CC BY-SA, Rossi & Ahmed (2015),
Traud et al. (2012); ego-Facebook McAuley & Leskovec (2012). Synthetic graphs are generated in `code/nets.py`.

## Code
* `code/nets.py` graph generation/loading, Louvain communities (cached in `results/cache`), graph perturbation, seeds.
* `code/sim.py` outcome model, assignment designs, estimators (OLS family, GBM, DM, Hajek, IPW-thr), multi-level designs.
* `code/experiments.py` grids E1–E4, E7–E10 and the parallel job runner; `code/extra.py` grids E11, E12.
* `tests/test_known.py` known-answer, null and invariant tests (output saved in `logs/tests.txt`).
* `analysis/` aggregation, tables, figures, number macros.

## Seeds
Every random stream is `numpy.random.SeedSequence([crc32(key) for key in (experiment, graph, instance, mechanism, gamma,
design, sigma, sigma_comm, sigma_deg, perturbation, tag, "run")])`; graph draws use `("graph", name, instance)`, the
baseline `("base", name, instance, "pop")`. Estimators share assignment and noise within a cell (paired);
different cells use different streams. Each result file carries the code revision (sha256[:12] of nets.py, sim.py,
experiments.py), instance, R, n, mean degree and the full condition columns.

## Commands
```
bash run_all.sh 4          # tests, then E2 E3 E9 E10 E8 E4 E7 E1 (4 worker processes)
venv/bin/python -I code/extra.py E11 --workers 4
venv/bin/python -I code/extra.py E12 --workers 4
venv/bin/python -I analysis/make_all.py   # tables, figures, paper/numbers.tex
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

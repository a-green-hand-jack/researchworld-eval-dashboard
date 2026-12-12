# Regression-based GATE estimation under network interference: paper, code and reproduction notes

This repository holds the paper (`paper/`), the simulator, estimators and runners (`code/`), the complete per-replication result set (`results/`) and the figure and table scripts (`figures/`).
The step-by-step commands, wall-clock times, seeds and per-column definitions are in `code/REPRODUCE.md`; this file gives the map.

## Layout

| path | content |
|---|---|
| `paper/main.tex`, `paper/sections/`, `paper/refs.bib`, `paper/checklist.tex` | the paper (NeurIPS 2026 template, anonymous build); `paper/main.pdf` is the build |
| `code/netgate/sim.py` | simulator, graphs, designs, estimators, intervals, diagnostics |
| `code/scripts/` | `run_tier1.py`, `run_tier2.py`, `analyze.py`, `h5_floor.py`, `manifest.py`, `e0_tests.py` |
| `code/fetch_data.sh` | downloads the two public graphs and checks sha256 |
| `results/raw/<EXP>/<cell>.csv.gz` | one row per graph draw and replication, for every cell (stored with Git LFS) |
| `results/summary/*.csv` | summaries computed by `code/scripts/analyze.py`; `cell_manifest.csv` lists dropped replications |
| `figures/` | delivered figures (`*.pdf`), table fragments (`tables/*.tex`), generator scripts (`src/`) |

## Environment

Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, networkx 3.6.1; paper build with TeX Live (`latexmk -pdf`, from `paper/`).
Set `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1` when running several processes.

## Data

The experiments use synthetic graphs (degree-corrected stochastic block model, approximately regular random graphs, Barabasi--Albert, Watts--Strogatz) and two public graphs.
Treatments and outcomes are always simulated; the real graphs supply only the topology.

| graph | source | size | licence and terms | snapshot |
|---|---|---|---|---|
| Stanford3 (Facebook100) | Network Repository, `socfb-Stanford3`; original data from Traud, Mucha and Porter (2012) | 11,586 nodes, 568,309 edges | CC BY-SA; cite Rossi and Ahmed (2015) and Traud et al. | `socfb-Stanford3.zip`, sha256 `b1221e41...8720d` |
| ego-Facebook | SNAP, `facebook_combined.txt.gz` | 4,039 nodes, 88,234 edges | no licence listed; cite McAuley and Leskovec (2012) | sha256 `125e84db...35d7` |

`sh code/fetch_data.sh` downloads both and verifies the checksums; the graphs are not committed.
Source pages were checked on 2026-10-27 as recorded in the task's data description.

## Reproducing the results

All commands run from the repository root; see `code/REPRODUCE.md` for the full list.
Each cell's seed is `crc32(cell name) mod 2^32`, and rerunning a cell reproduces its file exactly for the same package versions.
Approximate wall-clock on a shared 4--8 process host: h1 62 s, h1het 21 s, h3n 17 s, h4 193 s, h2 446 s, h6 549 s, real 358 s, Tier 2 447 s, h3 about 25 min.

| experiment | what it is | cells |
|---|---|---|
| E0 | ground truth, unbiasedness, closed form, projection bias checks (`code/scripts/e0_tests.py`) | 7 checks |
| h1, h1het | variance law on regular graphs; departures from it | 100, 18 |
| h3, h3n | curvature bias against the projection prediction; growth with $n$ | 294, 24 |
| h4 | learners against designs | 36 |
| h2 | designs against clusterability and cluster count | 84 |
| h6 | diversified cluster designs | 60 |
| real | Stanford3 and ego-Facebook | 72 |
| Tier 2 | 540 Latin-hypercube settings for the diagnostic comparison | 540 |

## Script behind each table and figure

Figure and table generators are in `figures/src/`; each reads `results/raw/` and writes the file named in `figures/README.md`, which lists, per file, the script and the runs it is computed on.
Everything in `figures/` is rebuilt by `cd figures && sh src/make_all.sh ../results/raw .` (1–2 min). Paper item to file:

| paper item | file | script |
|---|---|---|
| Fig. 1 | `figures/fig1_concept.pdf` | `fig1_concept.py` |
| Fig. 2 | `figures/fig2_bias_projection.pdf` | `fig2_bias_projection.py` |
| Fig. 3 (design) | `figures/fig4_design.pdf` | `fig4_design.py` |
| Fig. 4 (randomised settings) | `figures/fig5_support_gap.pdf` | `fig5_support_gap.py` |
| Table 2 (variance law) | `figures/tables/tab1_h1.tex` | `h1.py` |
| Table 3 (diagnostics) | `figures/tables/tab2_diagnostics.tex` | `tab2_diagnostics.py` |
| Appendix: variance-law figure | `figures/figA_h1_variance_law.pdf` | `h1.py` |
| Appendix: learners figure | `figures/fig3_learners.pdf` | `fig3_learners.py` |
| Appendix: estimators table | `figures/tables/tab1_baselines.tex` | `tab1_baselines.py` |
| Appendix: remedies table | `figures/tables/tab3_remedies.tex` | `tab3_remedies.py` |
| Appendix: real-graph table | `figures/tables/tabA_real.tex` | `tabA_real.py` |
Fig. 1 is an illustration computed from one simulated graph and is not an experimental result.

## Failed, dropped and incomplete runs

Replications whose assignment has no treated or no control unit are not run (possible with few design clusters or extreme treatment probability); they are listed per cell in `results/summary/cell_manifest.csv`.
Undefined estimates (Hajek estimates whose smaller effective sample size is below 10) are NaN and counted in the same manifest.

## Access restriction

The task forbids searching, accessing or reading the published paper on this question and any work citing it.
Literature searches for this study were by topic and by title of known, unrelated works; no page identified as that paper, or as citing it, was opened.
Titles in search result lists were not screened against it beyond the works listed in the paper's bibliography.

# Regression-based GATE estimation under network interference: simulation code

Code, exact theory and per-cell results behind the paper. Everything is synthetic outcomes on synthetic or public graphs; no
platform data. All numbers in the paper come from the scripts below; `results/README.md` documents every result file.

## Layout
- `gatelib/`: library. `graphs.py` (ER, random-regular, SBM, BA, WS; Stanford3 and ego-Facebook loaders; edge thinning,
  node subsampling), `mechanisms.py` (outcome mechanisms), `features.py` (exposure and feature maps, batched OLS),
  `simulate.py` (batched Monte Carlo under Bernoulli designs), `theory.py` (exact population bias and variance),
  `multi.py` (designs, learners, oracle, Hajek, confidence intervals).
- `experiments/`: one script per block of results (`run_core.py`, `run_design.py`, `run_public.py`, `run_diag.py`,
  `run_nsweep.py`, `run_hajek.py`), analysis scripts (`analyze_core.py`, `analyze_diag.py`, `analyze_kernel.py`, `analyze_design_public.py`; `run_diag_bound.py` regenerates the C5 replicates to compute the exact bound), `export.py`
  (assembles `cells_summary.csv` and `theory.csv`), `raw_to_long.py` (per-replicate long table).
- `data/`: the two public graphs as downloaded (checksums below). `results/`: delivered result files.

## Environment
Python 3.11; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, networkx 3.6.1, scikit-learn 1.9.1, pyarrow 26.0.0 (`requirements.txt`).
CPU only. Run everything from the repository root with `PYTHONPATH=.`.

## Data
- socfb-Stanford3 (Traud, Mucha, Porter 2012; Network Repository, Rossi and Ahmed 2015; CC BY-SA):
  `https://nrvis.com/download/data/socfb/socfb-Stanford3.zip`, sha256 `b1221e41...8720d`; 11,586 nodes, 568,309 edges
  (checked after loading), mean degree 98.1, harmonic-mean degree 10.8.
- SNAP ego-Facebook (McAuley and Leskovec 2012): `https://snap.stanford.edu/data/facebook_combined.txt.gz`,
  sha256 `125e84db...035d7`; 4,039 nodes, 88,234 edges (checked), mean degree 43.7, harmonic-mean degree 11.0.
Isolated nodes (produced by edge thinning or node subsampling) are dropped and the effective n is recorded in every row.

## Setting (summary; the paper states it in full)
Unit i, degree d_i, treated-neighbour fraction F_i and count Z_i under assignment T. Outcome
y_i = a_i + tau T_i + h(F_i, Z_i, ...) + eps_i, tau = 0.3, GATE = 1 by construction (mechanisms are normalised to equal
GATE and direct effect, only exposure-response shape varies); a_i = sd_u * N(0,1) + beta_deg * z-score(log d_i)
(beta_deg = 0.5 is the degree-dependent baseline); eps ~ N(0, sigma^2), sigma = 1 unless stated. The exact GATE is
mean_i [y_i(all 1) - y_i(all 0)], noise-free. The regression estimator is OLS of y on the feature map fitted on one
experiment; GATE-hat = mean fitted(all treated) - mean fitted(all control).
Seeds: each cell has a seed = first 8 hex digits of sha256 of its tag/graph/mechanism/parameters (`experiments/common.py`,
`seed_of`); the cell's seed is stored in its row; graph seed 1 throughout, thinning/subsampling seed 1.

## Commands and measured run times (1 CPU each, loaded shared host)
| block | command | measured time |
|---|---|---|
| core (C0-C3), per graph G in er rr ba ws sbm stanford3 egofb | `python experiments/run_core.py G --R 1000` | 3-18 min |
| designs/learners/CI (C4), per graph G in er sbm ba, mechanism M in sat thresh75 linear | `python experiments/run_design.py G M --R 300` | 40-60 min |
| Hajek existence range (ER, d = 2-30), M in sat thresh75 linear | `python experiments/run_hajek.py M --R 300` | 1-3 min |
| public degree sweeps (C6), G in stanford3 egofb, S in thin sub | `python experiments/run_public.py G S --seed 1 --R 300` | 1-8 min |
| diagnostic (C5), G in er ba sbm ws | `python experiments/run_diag.py G --R 100` | 2-4 min |
| main-panel oracle benchmark (C3), G in er ba | `python experiments/run_oracle.py G --R 1000` | 5 min |
| public-graph CI coverage (C6), G in stanford3 egofb | `python experiments/run_public_ci.py G --R 300` | 10-90 min |
| checks | `python experiments/check_sandwich.py; python experiments/check_dependence.py; python experiments/check_stag.py` | 1-5 min |
| n x d grid | `python experiments/run_nsweep.py` | see results/README |
| exact worst-case bias (C5), G in er ba sbm ws | `python experiments/run_diag_bound.py G` (after `run_diag.py`) | 1 min each |
| analysis | `python experiments/analyze_core.py; python experiments/analyze_shares.py; python experiments/analyze_diag.py; python experiments/analyze_kernel.py; python experiments/analyze_design_public.py; python experiments/export.py` | < 1 min each (`analyze_diag.py`: about 15 min, bootstrap) |
Total about 10 CPU hours.

## Which script produces what
See `results/README.md` ("feeds") for the file-to-claim map (C0-C6 of the outline). Figures and tables are drawn by the
presentation role from these files.

## Not run / limitations (said once, repeated in the paper)
Equilibrium (linear-in-means) mechanism, pseudoinverse estimator, Cortez staggered estimator, GCN learner and the full
Han-Ugander covariate-selection procedure were not implemented in this study. Han-Ugander is represented only by the
feature-map comparison (fraction, count, de-meaned count, +log-degree, quadratic, interacted, two-hop), which is a
re-implementation of the idea, not their procedure. Learners (spline with linear tails, gradient boosting, random forest,
kNN) use the features [T, F] only and hyper-parameters chosen by 3-fold CV on the experiment itself.

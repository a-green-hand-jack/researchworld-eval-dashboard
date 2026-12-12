# figtab-repo

Generators for the paper's figures and tables. Delivered outputs go to `figures/` of `paper-repo` (`dev`);
tables are LaTeX fragments in `figures/tables/`. Inputs are the per-case result files under `results/` of
`paper-repo` (owned by `experiment-repo`; contract in `experiment-repo`#3). Each generator is `src/fig*.py` /
`src/tab*.py`, takes the results directory and the output directory as arguments, and fails on a missing
input rather than drawing anything. `manifest.md` (to come with the first generator) maps each output to its
script, input files and claim. `src/style.py` holds the venue geometry and one encoding per estimator/model.

# When Can Regression Recover Global Treatment Effects under Network Interference?

The paper studies the contrast between treating everyone and treating no one, using one randomized assignment on a network per fit. It combines a finite-assignment risk analysis with simulations on synthetic and public graph topologies. The experimental outcomes are synthetic.

## Reproduce the study

- **Inspect the evidence.** The shipped outputs under `analysis/results/` include both the pilot and primary per-trial records, eligibility flags, and summary tables. For a Git checkout containing LFS pointers, run `git lfs pull` before opening them. [Results guide](analysis/RESULTS.md) maps the main comparisons to these outputs.
- **Recompute from scratch.** [Analysis instructions](analysis/README.md) specify the CPU environment, exact run commands, public-graph download and checksum, seed streams, elapsed times, and definitions of the per-trial outputs. The undirected graph is downloaded from SNAP, not mirrored; no real treatment assignments or outcome data are used.
- **Regenerate the displays.** [Display instructions](figures/README.md) map every figure and table to its inputs, regeneration command, and graph or trial selectors. The scripts can read either the shipped results or the independently reproduced outputs.

## Build the paper

From the repository root, run the following with TeX Live and `latexmk`:

```sh
TEXINPUTS=./venue: latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=build paper/main.tex
```

The result is `build/main.pdf`. The source uses the official [NeurIPS 2026 Main Track template](https://neurips.cc/Conferences/2026/CallForPapers) in preprint mode; this report is not a conference submission.
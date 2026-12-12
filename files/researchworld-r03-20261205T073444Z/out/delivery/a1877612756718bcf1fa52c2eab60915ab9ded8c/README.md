# Predicting Held-Out Benchmark Scores

This release studies which whole benchmarks to run when only a small number of scores can be obtained for a new model. It keeps the incomplete MTEB embedding bank and the complete six-task Open LLM Leaderboard bank separate.

- **Paper:** `paper.pdf`; the LaTeX entry point is [`manuscript/paper.tex`](manuscript/paper.tex). The official NeurIPS 2026 package and provenance are in [`venue/`](venue/).
- **Reproduce the experiments:** [`analysis/README.md`](analysis/README.md) gives the pinned data, CPU environment, commands, outputs, and case-level schemas. [`analysis/PROVENANCE.md`](analysis/PROVENANCE.md) describes source conditions and unsuccessful runs. If cloning the source, fetch the bulk artifacts with `git lfs pull`.
- **Look up probe panels:** The `panels.parquet` file in each `analysis/results/cases/<bank>/<split>/<regime>/fold*/` directory lists ordered probes by target block, selector and budget `k`. For the primary deployment replay, use `group/natural`, `block='@complement'` and the desired `selector` (e.g. `pooled`). Match zero-based probe indices in `panel` to rows in [`analysis/results/prepared/<bank>/tasks.csv`](analysis/results/prepared/), with `<bank>` equal to `mteb` or `open`.
- **Recreate displays:** [`exhibits/README.md`](exhibits/README.md) maps each asset to its producing command and evidence. Once the assets are present, the manuscript compiles offline from this directory with `TEXINPUTS=./venue: latexmk -pdf -interaction=nonstopmode -halt-on-error manuscript/paper.tex`.

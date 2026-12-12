# Evaluating Benchmark Scores After Prompt Search

The paper source starts at [`paper/paper.tex`](paper/paper.tex) and uses the official NeurIPS 2026 Main Track style. The versioned delivery contains the built `paper.pdf` alongside the source and replication material.

## Reproduce the study

1. **Retrieve the delivered cases** with `git lfs pull` in a Git checkout. If starting from a release archive, use the bundled files rather than any Git LFS pointer copies.
2. **Recompute the analysis or regenerate the answers.** [`replication/README.md`](replication/README.md) gives the pinned dependencies and external assets, complete inference and simulation commands, and expected runtimes. Use the delivered answer matrix to reproduce the replay scores without model inference, or fetch the pinned weights and benchmark to regenerate answers. [`replication/SCHEMA.md`](replication/SCHEMA.md) maps each estimate to its per-case records, summary and computing function. [`replication/EXECUTION.md`](replication/EXECUTION.md) records design deviations and unsuccessful runs.
3. **Regenerate displays.** From the delivery root, install the pinned analysis and rendering dependencies in the same environment:

   ```sh
   python3 -m pip install -r replication/requirements.txt matplotlib==3.11.2 PyMuPDF==1.28.2
   ```

   [`figures/README.md`](figures/README.md) lists the generation commands and maps each rendered figure and table fragment to the exact analysis inputs and units. Rendering reads executed summaries and cases, not benchmark data or model weights.
4. **Compile the paper** once the rendered assets are present. Run from the delivery root with TeX Live and `latexmk`; compiling does not require network access or model inference:

   ```sh
   TEXINPUTS="$PWD/venue//:" BIBINPUTS="$PWD:" \
     latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
       -outdir=.build paper/paper.tex
   cp .build/paper.pdf paper.pdf
   ```

`replication/cases/` keeps the real experiment separate from the two kinds of simulation: known-probability mechanism experiments and calibration on fixed synthetic frames. The paper's Monte Carlo limits describe precision under the specified replay designs, not uncertainty across new datasets or models.

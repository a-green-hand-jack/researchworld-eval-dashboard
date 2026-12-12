# Which Whole-Benchmark Scores Help Predict a New Model?

The study asks how well a small set of whole-benchmark runs can predict a new model's scores on the benchmarks it did not run. Its evaluations distinguish accuracy on each policy's own remaining benchmarks from accuracy on common targets.

## Reproduce the findings

- [`analysis/README.md`](analysis/README.md): CPU environment, pinned score sources and permissions, seeds and fold identities, all-arm replay and scoring, keyed outputs, expected and measured resources, and failed or superseded runs. Start with report replay to verify and reduce the archived forecasts without refitting; use full replay to regenerate them from the pinned upstream data.
- [Regenerate all 13 exhibits](presentation/README.md#regenerate-all-13-exhibits-from-the-release-root): a pinned CPU environment and one command to regenerate and check every figure and table from the supplied analysis records. The worked forecast and numerical controls in the text are reproduced by the trace and theory commands in the analysis instructions.
- [`design/study.md`](design/study.md): question, planned comparisons, and conditions. [`design/positioning.md`](design/positioning.md): sources and their relation to the study.

Use `git lfs pull` if the analysis files in a Git checkout are pointers. No GPU is needed. The release does not include the original OLL Parquet; the derived case records do make all 10,740 retained OLL scores recoverable. The upstream dataset card does not state a dataset license. The verified three-worker full replay from cached inputs finished in about 320 seconds and left about 1.67 GB of scratch files; the latter is the final apparent footprint, not an instrumented peak. Run one replay at a time in a fresh scratch directory.

## Build the paper

The PDF is `paper.pdf`; the LaTeX entry point is `manuscript/paper.tex`. To rebuild from the release root with TeX Live (pdfLaTeX, BibTeX, and `latexmk`), run:

```sh
sh manuscript/build.sh
```

The build uses the bundled NeurIPS 2026 style and runs offline. Compiler intermediates go in `manuscript/build/`.
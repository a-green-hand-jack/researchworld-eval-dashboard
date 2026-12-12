# When Does Binning Narrow Exact Prevalence Intervals for a Fixed Audit?

This bundle contains the anonymous NeurIPS 2026 submission-format manuscript, its LaTeX sources, and the fixed-frame audit experiment. `paper.pdf` is included in the published release; it is built from `manuscript/paper.tex` with the official style in `venue/`. The manuscript includes the technical appendix and completed paper checklist.

## Reproduce the results

Follow [`experiment/README.md`](experiment/README.md) for pinned software and the two replay modes. `reproduce.sh replay` regenerates the summaries from the released per-audit records, and `reproduce.sh full` regenerates the native reference tables and every interval before summarizing. Both retrieve the same hash-verified benchmark inputs; no predictor is retrained. Use a CPU-only x86-64 environment. The frozen evaluation and reduction took about four minutes on four CPU workers; the clean full and report-only rehearsal together took about eight minutes on three. See [`experiment/results/validation/EXECUTION.md`](experiment/results/validation/EXECUTION.md) for timings, resource conditions, preliminary and stopped runs, and the exact scope of replay agreement. On a Git clone, materialize the `experiment/results/` Git LFS files before replay.

- [`experiment/config/final.json`](experiment/config/final.json): the frozen seed stream, repetitions, code and input hashes, and numerical settings.
- [`experiment/results/`](experiment/results/): all paired draws, full summary CSVs, prespecified comparison and implementation checks. Widths in those CSVs are prevalence fractions; plots and paper text use percentage points when reporting absolute width effects.
- [`figures/README.md`](figures/README.md): figure and table generation commands and input mappings.
- [`manuscript/audit/`](manuscript/audit/): source support, claim anchors, and manuscript-to-implementation checks. These audits do not replace the experiment or the per-case results.

To typeset the manuscript from the root after the exhibit assets are present, run `bash manuscript/build.sh` with pdfLaTeX, BibTeX and `latexmk`. The offline build does not run the experiments, retrieve data, or require the external R source.

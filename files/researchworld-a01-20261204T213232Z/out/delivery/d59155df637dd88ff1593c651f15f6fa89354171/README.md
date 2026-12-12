# Targeted score improvements and first place on multitask leaderboards

This study audits the minimum number of published task scores an entrant would have to improve to become sole first at a given per-task score cap. It compares the arithmetic mean, conventional median, and Borda on fixed HELM MMLU and Open LLM Leaderboard V2 snapshots. The calculation is a score-space counterfactual, not a model training or evaluation procedure.

## Reproduce the results

1. Follow [`analysis/README.md`](analysis/README.md) to fetch the pinned public input snapshots, verify their SHA-256 hashes, and reproduce the primary, targeting, and sensitivity runs on CPU. The guide records the Python dependencies, numerical conventions, seeds, run times, and output schemas. The original archives are fetched from their hosts, not relicensed or redistributed here.
2. The bundled tables under `analysis/results/` carry the primary and sensitivity cases, including finite breadth, supports, replay margins, and the statuses of unsuccessful cases. In a Git checkout, materialize them with `git lfs pull` before use. New runs can generate fresh copies using the same guide.
3. Follow [`figures/README.md`](figures/README.md) to render the tables and vector figures and check their input-to-output map. The renderers consume the result tables, not the original leaderboard archives.

## Paper and LaTeX source

- The release archive includes the anonymous manuscript at `build/paper.pdf`, with the supplement and checklist in the same file. `paper/main.tex` is the LaTeX entry point and uses the official NeurIPS 2026 Main Track review style. This is a research delivery, not a conference submission.
- `venue/README.md` identifies the official template and records the upstream source and hashes. `related/references.bib` contains the paper's references.
- From the root of the source bundle, compile with the vendored template and shipped graphics using:

  ```sh
  TEXINPUTS=./venue//: latexmk -pdf -interaction=nonstopmode -halt-on-error \
    -file-line-error -outdir=build -jobname=paper paper/main.tex
  ```

  This is the command declared in `.forgejo/document.json`. It writes `build/paper.pdf` and does not fetch data or rerun experiments. The system build uses Latexmk 4.79, pdfTeX 1.40.24, and BibTeX 0.99d from TeX Live 2022, including the `environ`, `natbib`, `lineno`, `microtype`, `xurl`, and `hyperref` packages.

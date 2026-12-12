# One-shot SHAP reliability on tabular classifiers

The release archive includes the review-format manuscript at `build/paper.pdf`. No build is needed to read it. The complete LaTeX source starts at [`paper/main.tex`](paper/main.tex) and uses the unmodified NeurIPS 2026 Main Track style in [`venue/template/`](venue/template/). To rebuild the PDF from source, run from the package root with TeX Live and `latexmk`:

```sh
TEXINPUTS="$PWD/venue/template:" BIBINPUTS="$PWD:" latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build -jobname=paper paper/main.tex
```

This command uses the packaged exhibits and writes `build/paper.pdf`; it does not refit predictors or regenerate results.

## Reproduce the evidence

1. The release archive already includes the bulk results. In a Git checkout instead, run `git lfs pull` to obtain the same files. To validate the case-vector archive before extracting it, run `sha256sum analysis/results/raw-artifacts.tar.gz` and compare with the digest in the analysis guide.
2. Start at [`analysis/README.md`](analysis/README.md) for the pinned Python environment, source URLs and checksums, data preparation and fit commands, seed schedule, calibration lock, and rerun instructions. Execute the analysis commands from `analysis/`. The [compute ledger](analysis/results/COMPUTE_LEDGER.md) distinguishes measured request latency, elapsed time by analysis family, and tracked CPU consumption, including pilot and unsuccessful work.
3. To inspect the measured study without refitting, use `analysis/results/exports/` (per-request and per-case records), `analysis/results/summaries/` (rates, intervals and comparison tables), and `analysis/results/raw-artifacts.tar.gz` (fixed fits and per-case attribution vectors). The analysis guide documents how to restore the archive and regenerate summaries from the measured records.
4. To regenerate exhibits without rerunning fits, install [`figures/requirements.txt`](figures/requirements.txt) and follow [`figures/README.md`](figures/README.md). Its main renderer reads the packaged summaries and exports; the development-reference table uses a separate command and reads the frozen development checks.
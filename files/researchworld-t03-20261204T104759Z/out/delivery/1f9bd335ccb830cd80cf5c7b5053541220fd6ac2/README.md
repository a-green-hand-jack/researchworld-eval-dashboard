# When Is One SHAP Run Enough?

This study audits the numerical reliability of displaying the three largest-magnitude SHAP attributions with their signs after one budgeted run on a fitted tabular model. Its reference is the exact attribution vector for the same score, background, and original-field masking game.

## Paper

The release includes `paper.pdf`; its LaTeX entrypoint is `paper/main.tex`. It uses the unmodified NeurIPS 2026 Main Track style in `venue/neurips_2026.sty` and the anonymous review layout. It is a research artifact, not a submission or accepted paper.

To reproduce the PDF from the released sources, install TeX Live with `latexmk`, pdfLaTeX, BibTeX and the standard LaTeX recommended/extra packages. Run from the root (no network is needed for this step):

```sh
TEXINPUTS=./venue//: latexmk -pdf -interaction=nonstopmode -halt-on-error \
  -outdir=.paper-build paper/main.tex
```

The output is `.paper-build/main.pdf`.

## Reproduce the results

- [`analysis/README.md`](analysis/README.md) specifies the pinned CPU environment, source versions, download and checksum verification, split and seed generation, calibration and test commands, and the inputs to each observed estimate. It gives both a full rerun and a shorter route from the released scored requests to the reported results.
- [`presentation/README.md`](presentation/README.md) maps each figure and table to the analysis that generates it. To redraw from the released summaries without fetching source data, install `presentation/requirements.txt` and run `python presentation/render_all.py` at the root. Then rebuild LaTeX as above. The shorter route in `analysis/README.md` also regenerates the summaries themselves from the recorded requests.

The data are publicly obtainable from their original providers; the reproduction instructions fetch the exact source bytes. The released observations contain study keys for comparing repeated requests on the same case, not the source records or source identifiers. The association with the public source is reproducible locally; these keys are not a formal anonymization guarantee.
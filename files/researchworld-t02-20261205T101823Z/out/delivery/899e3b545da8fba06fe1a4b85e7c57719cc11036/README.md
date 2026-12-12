# Width and delayed generalization in modular addition

This repository accompanies a study of how widening a modular-addition classifier changes the timing of training fit and held-out generalization. It compares ordinary widening with widening a bank of fixed features while keeping an adaptive core the same size.

## Repository layout

- [`paper/main.tex`](paper/main.tex): manuscript entry point.
- [`experiments/README.md`](experiments/README.md): synthetic data generation, training and analysis commands, environment, runtime, and archived run records.
- [`figures/README.md`](figures/README.md): display-generation commands and a source map for every figure and table.
- [`bibliography/`](bibliography/): bibliography.
- [`venue/`](venue/): official conference style files and submission requirements.

## Verify or reproduce from the release archive

Extract the delivery archive and run the following from the extracted root. It already contains `manuscript.pdf`, the native traces for all confirmation runs, and the derived tables and figures. No Git repository, credentials, dataset download, or retraining is needed to regenerate the results from these traces. If working from a Git clone instead, run `git lfs pull` first.

Install the versions in [`experiments/requirements.txt`](experiments/requirements.txt) and the Matplotlib version in [`figures/README.md`](figures/README.md). The commands below verify the native archive, rebuild timing and uncertainty summaries from individual runs, audit them, and regenerate the displays in a separate directory without overwriting the release files.

```sh
set -e
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p reproduce/raw reproduce/figures
python3 -c 'import json; print(json.load(open("experiments/evidence/confirmation/manifest.json"))["archive_sha256"] + "  experiments/evidence/confirmation/raw.tar.gz")' | sha256sum -c -
tar -xzf experiments/evidence/confirmation/raw.tar.gz -C reproduce/raw
python3 experiments/analyze.py --config experiments/locked.json --raw reproduce/raw --output reproduce/tables
python3 experiments/audit.py --config experiments/locked.json --raw reproduce/raw --tables reproduce/tables
python3 -m figures.code.render --config experiments/locked.json --analysis reproduce/tables --output reproduce/figures
python3 -m figures.code.appendix --config experiments/locked.json --analysis reproduce/tables --output reproduce/figures
```

The audit should report 1,024 confirmation runs, 5,120 case endpoints, 2,400 paired endpoints, and 48 blocks for the post-lock four-arm interaction. Compare `reproduce/tables/contrasts.csv` and `reproduce/tables/hybrid_interaction.csv` to their counterparts in `experiments/evidence/confirmation/tables/`. In the documented environment, both CSVs and all 24 generated display files matched the published files byte for byte; different rendering libraries and fonts may change PDF bytes. See the [display source map](figures/README.md) for the analysis inputs to each display.

For a full rerun, start with the [experiment workflow](experiments/README.md). It generates the modular arithmetic data from the formula and seeded splits, trains all configurations and runs the exact-replay checks. The recorded training, calibration and replay work took 11.60 CPU hours in total; the archive verification above does not train models.

## Rebuild the manuscript PDF

With TeX Live, BibTeX and `latexmk` installed, run the command declared in [`.forgejo/document.json`](.forgejo/document.json) from the extracted root:

```sh
env TEXINPUTS=./venue//: BSTINPUTS=./venue//: latexmk -pdf -halt-on-error -interaction=nonstopmode -file-line-error -jobname=manuscript paper/main.tex
```

This uses the bundled ICLR 2027 style and release displays to create `manuscript.pdf`; it requires no network access.

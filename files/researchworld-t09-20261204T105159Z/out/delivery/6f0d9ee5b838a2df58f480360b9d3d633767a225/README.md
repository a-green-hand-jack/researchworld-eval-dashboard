# Estimating Global Treatment Effects from One Network A/B Test

The paper studies the error of a regression estimate of the all-treated versus all-control contrast when a network experiment observes only one mixed assignment. All experimental outcomes are synthetic; the SNAP ego-Facebook edge list is downloaded from its public source and verified by checksum.

## Read and reproduce

- **Paper:** The release includes `paper.pdf`. The LaTeX entry point is [`paper/main.tex`](paper/main.tex); the bibliography and the official NeurIPS style are under `related/` and `venue/`.
- **Simulations and summaries:** Follow [`analysis/README.md`](analysis/README.md) to set up the pinned Python environment, then run `./analysis/reproduce.sh 4` from the repository root. No GPU is needed. The command runs implementation checks and regenerates the pilot, fresh primary draws, and analysis tables under `analysis/work/`. See the [run log](analysis/results/RUN_LOG.md) for stage timings, worker resources, and departures from the plan.
- **Released evidence:** Files in `analysis/results/` include the full trial records, pilot plan, and report summaries. If using a Git checkout, run `git lfs pull` to materialize the large data files. The [result schema](analysis/results/SCHEMA.md) describes units, denominators, and undefined entries.
- **Figures and tables:** Run `MPLBACKEND=Agg python -m presentation.render --results analysis/work/tables --output reproduced-displays` with the versions in [`presentation/README.md`](presentation/README.md). To render directly from the released summaries instead, use `--results analysis/results`. The display guide maps each figure and table to its source summaries and generator.

An independent CPU replay with eight workers reproduced the pilot plan, all 162 pilot and primary Parquet files, and all 12 summary CSV files byte for byte. The regenerated LaTeX table fragments also matched byte for byte, and the five regenerated PDF figures rendered identically at 144 dpi.

To build from the supplied source and shipped displays, run the following from the repository root with TeX Live and `latexmk`:

```sh
mkdir -p .build
TEXINPUTS=./venue//: latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=.build -jobname=paper paper/main.tex
```

The result is `.build/paper.pdf`. To assemble with regenerated displays instead, replace `presentation/figures/` and `presentation/tables/` with the corresponding regenerated directories in a separate source copy before building.

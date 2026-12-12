# How Many Tasks to First Place?

The NeurIPS 2026–formatted manuscript is `paper.pdf` in the release. Its source is `paper/main.tex`, with `paper/checklist.tex`, `related/references.bib`, and the pinned official style in `venue/`. To rebuild the PDF offline from the release root with TeX Live and latexmk, run `sh paper/build.sh`.

To reproduce the numerical audit and displays on a Linux x86-64 CPU, create an environment with Python 3.11.2 and install the pinned packages from the release root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r paper/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
```

Then follow [`analysis/README.md`](analysis/README.md) to fetch and verify the two pinned public score tables, run the audit, and reproduce the per-entrant outputs. Follow [`presentation/README.md`](presentation/README.md) to regenerate the figures and tables before rebuilding the PDF. No model training or evaluation-item downloads are required.

A sequential rerun on one CPU (4 GiB allocated) took about **4 minutes 15 seconds** for the audit, validation, and display regeneration, excluding dependency installation, data retrieval, and the LaTeX build. All 36 delivered numerical CSVs reproduced byte-for-byte. The first timing attempt stopped before any computation because `/usr/bin/time` was unavailable; the successful rerun used Bash's `time`.
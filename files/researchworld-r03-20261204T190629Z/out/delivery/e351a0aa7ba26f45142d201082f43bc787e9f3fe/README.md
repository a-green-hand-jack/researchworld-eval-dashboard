# Benchmark Panels for New Models

This study asks which whole benchmarks to run on a new model when historical leaderboard scores are incomplete. It distinguishes matched-target prediction error from the error and coverage of replaying a panel on the leaderboard as recorded.

## Read the release

Download and extract the `delivery-*.tar.gz` attachment. Open **`paper/main.pdf`** for the paper; **`paper/main.tex`** and its inputs hold the LaTeX source. **`study/artifacts/runs/`** holds the per-case Parquet data, including selected panels, held-out split membership, availability and observed-target predictions. The release archive contains the actual Parquet bytes, not Git LFS pointers. If using a Git checkout instead, run `git lfs pull` to fetch the bulk files.

- [`study/README.md`](study/README.md): pinned input sources, environment, seeds, timings, and run instructions.
- [`study/RESULTS_SCHEMA.md`](study/RESULTS_SCHEMA.md): how to join the per-case files and interpret the reported metrics.
- [`display/README.md`](display/README.md): data-to-display map and rendering options.

## Regenerate the displays from upstream scores

Run from the extracted release directory on Linux with Python 3.11. The commands use only CPUs, download pinned public score archives, and write regenerated artifacts to `work/`; they do not depend on the shipped case or summary files. See the study guide for download sizes and measured run times.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r study/requirements.txt matplotlib==3.11.2 PyMuPDF==1.28.2
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1

mkdir -p work/artifacts/source
python study/acquire.py --raw work/raw --output work/data
cp work/data/*.json work/artifacts/source/
while IFS= read -r run; do
    bash study/run_matrix.sh "$run" work/data work/artifacts/runs || exit 1
done < <(bash study/run_matrix.sh list)
python study/theory.py --output work/artifacts/theory
python study/summarize.py --runs work/artifacts/runs --output work/artifacts/summary
python study/support_bound.py --runs work/artifacts/runs --output work/artifacts/summary
python display/render_displays.py --artifacts work/artifacts --output work/displays
```

To rebuild the paper against regenerated displays, repeat the last command with `--output display`, then run `cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error main.tex` with TeX Live installed.

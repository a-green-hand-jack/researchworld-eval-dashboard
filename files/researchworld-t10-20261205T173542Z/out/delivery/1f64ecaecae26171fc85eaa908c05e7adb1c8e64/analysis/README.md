# Fixed-score prevalence: analysis and reproduction

Read [the locked protocol](PROTOCOL.md), [data provenance](DATA.md), [result schema](SCHEMA.md), [confirmatory evidence notes](EVIDENCE.md), and [compute ledger](COMPUTE.md). This directory contains the executable methods, repeated-sampling evaluation, and numerical reduction for the fixed-input confidence-interval study. `methods.py` contains feasible estimators; `controlled.py` uses known population design/moments only in the controlled mechanism checks. Baselines are mapped to methods in `SCHEMA.md` and to formulas and source conventions in `PROTOCOL.md`.

## Reproduce on CPU

Tested on CPython 3.11.2 and Linux/x86-64. Use an isolated environment, with TLS verification and no paid APIs. Scientific dependencies and acquisition dependencies are pinned in `requirements.txt`; no ML model or GPU environment is required. From this directory:

```bash
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -m unittest -v
python acquire.py --data data
# Fast end-to-end check (interchangeable CLI, deliberately separate seed):
python run.py --phase pilot --limit 64 --data data --out replay/pilot \
  --cell controlled_rare_c_n50_N250_q4 --cell synthetic_step_n200_N1000 --cell real_galaxies_n200_N1000
python summarize.py replay/pilot --out replay/pilot-summary
```

The complete confirmatory CPU run (commands can run independently on separate single-CPU workers; use fresh output directories):

```bash
python run.py --phase main --lane controlled --data data --out replay/controlled
python run.py --phase main --lane synthetic  --data data --out replay/synthetic
python run.py --phase main --lane real       --data data --out replay/real
python summarize.py --require-full-main replay/{controlled,synthetic,real} --out replay/summary
python audit.py replay --data data > replay/corpus_audit.json
```

The runner writes one Parquet per cell, renaming the completed file atomically. `manifest.json` indicates successful run completion; a `.partial.json` or `.incomplete` file is not a completed corpus. Paths and hashes within each lane's manifest connect each `id` to its attempt file. The reducer requires a complete set of unique replicate IDs for every method at every included cell, and `--require-full-main` additionally requires the full design. The confirmatory fits consumed 26.64 process-CPU minutes, separately from the reduction and audit (see `COMPUTE.md`); replay wall time depends on concurrency, machine contention and setup. Use executed manifests for timing, resource allocation and measured peak RSS for each stage. Files contain sorted identifiers, diagnostics and numeric endpoints; they are not inference data fed back into the methods.

## Replay and trace a cell

If using a Git checkout with LFS pointers, hydrate the result payload with `git lfs pull` before reading it. A result key in a display joins on `id` to `results/summary/cells.csv`; method/variant or contrast keys then identify rows in the applicable summary table. Look up `id` in the lane's `manifest.json` to locate the corresponding `cases/<id>.parquet`; `rep` is zero-based. `SCHEMA.md` documents the uncertainty types, denominators, and distinction between raw endpoints and optional support-clipped sensitivity lengths. `../displays/` in the paper bundle maps each paper display to its generating scripts and summary inputs.

```bash
python replay_case.py --phase main --cell real_galaxies_n200_N1000 --rep 70 --data data \
  --check results/real/cases/real_galaxies_n200_N1000.parquet
```

This regenerates the whole matched inference draw and verifies all method endpoints/diagnostics at the stored ID. Do not require bytewise identical replays on different architectures or BLAS implementations; the original bytes are independently hash-checked and the replay compares numerical values. Scientific results use the confirmatory stream only (see both distinct phase seeds and the exact program logic in `design.py`). No full score-atom oracle on real benchmarks, no refreshed score predictor, and no use of held-out truth in fitters. No known exposure to the prohibited paper or about-it material in this role.

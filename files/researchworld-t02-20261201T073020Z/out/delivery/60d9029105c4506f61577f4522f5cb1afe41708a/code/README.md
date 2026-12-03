# Grokking vs width — code, manifests, pre-registrations

- `grok/`: model, training/sweep driver (`python -m grok.sweep manifests/<name>.jsonl results/<dir> --shard i/N`), trajectory analysis helpers.
- `manifests/`: every sweep's cell list (`main1` Tier 1 p=53; `main1_pass2` extra seeds; `tier1b` ws arm and p=43; `tier1c` dense f; `c11wd`/`c11lr` C11; `c0` Nanda reference; `pilot*`).
- `prereg/`: PREREG.md (pass 1), v2a (ws, p=43), v2b (C8–C10), v2c (dense f, S1/S5, C11). Each file states what had been seen when it was frozen.
- `analysis/`: `export` (npz → `runs.csv`, `curves.parquet`), `pass1` (M, edge, delay, regimes, P(D) per arm), `boundaries`, `claims_v2b`, `claims_v2c`, `requests_rev21`, `requests_rev21b`, `c11_time_exponents`, `v1_verdicts`, `c0_table`; planning-stage tools (not part of `reproduce.sh`): `pass2_cells` (the frozen pass-2 cell rule), `power`, `run_power`, `synth_check` (power analysis and known-truth check, output `results/power/`), `size`, `steptime_table` (compute sizing).
- `reproduce.sh`: regenerates all tables from the raw sweep files. Column meanings: `tables/README.md`.

## Reproduction notes

**Environment.** Python 3.11.2; PyTorch 2.14.1 (CPU build), NumPy 2.4.6, pandas 3.0.6, SciPy 1.17.1, Matplotlib 3.11.2, PyArrow 26.0.0. No GPU; every training run uses one thread.

**Regenerating the analysis from the raw trajectories.** `bash reproduce.sh [REPS]` (default `REPS=1000`; robustness arms use `REPS/3`). It finds its own directory and the raw batches (`results/<sweep>/*.npz` in the experiment repository; `../results/raw/<sweep>/` and `../results/c0/raw/` in the delivery, selected automatically; `RAW=` overrides) and writes the tables to `tables/` next to the script (`T=` overrides), never over the delivered `results/`. The random streams are seeded, so the output does not depend on the machine.

*Checked.* The script was run end to end, in the delivery layout (raw batches only, one CPU, no git), at `REPS=1000`: 3 h 43 min wall on a loaded shared host. The regenerated `runs.csv` (2140 rows), the per-arm tables (`std53/`, `p43/`, `ws/`, `std53_pass1/`, all `robust_crit_*`), `c0_runs.csv`, `c11fine/runs.csv` and every file in `claims/` equal the delivered ones (numbers to 1e-12; JSON and CSV values); the exceptions are the commit-hash column (`unknown` when run outside git), the README files written by `write_readme` (not compared), and the two items below.
- `claims/requests_rev21_c8_position.json`: `rule.n_shared_crossing` was 6 in the first delivered copy and is 5 in the regenerated one (the five widths 16-64 with a crossing at both primes); the delivered copy was replaced by the regenerated one. No other number in the file changed.
- `claims/v1_verdicts_<arm>.json`: the four arms share one random stream when run in one process, so the P3 bootstrap intervals of the second to fourth arm differ in the third decimal from the delivered files, which were made one arm per process. `reproduce.sh` now runs one process per arm, as the delivered files were made; rerun that way (`--only <arm>`, `REPS=1000`) the three arms equal the delivered files exactly (1e-12). The first arm, `std53_pass1`, was identical in the shared-stream run already.

**Script to file map** (all under `analysis/`; outputs under `tables/`, delivered as `results/`):

| script | writes | runtime of the checked run (1 CPU, `REPS=1000`) |
|---|---|---|
| `export` | `runs.csv`, `curves.parquet`, `c11fine/runs.csv` | 0.3 min |
| `pass1` (per arm and criterion) | `<arm>/{fit_params,edge,delay,regimes,summary,...}`, `<arm>/robust_crit_*/`, `std53_pass1/` | 44 min (all arms, with `boundaries`) |
| `boundaries` | `<arm>/boundaries*`, delta fits | 0.5 min |
| `claims_v2b`, `claims_v2c` | `claims/claims_v2b.json`, `claims_v2c.json` | 15 min, 45 min |
| `requests_rev21`, `requests_rev21b` | `claims/requests_rev21_*.json`, `requests_rev21b_*.json` | 37 min, 32 min |
| `c11_time_exponents` | `claims/c11_time_exponents_fine.json` | 9 min |
| `v1_verdicts` | `claims/v1_verdicts_<arm>.json` | 40 min as one process (the four arms now run one process each) |
| `c0_table`, `write_readme` | `c0_runs.csv`, per-arm `README.md` | under 1 min |

**Cost of the sweeps** (training only, from `batch_wall_s` in `runs.csv`; one thread per batch, on a shared host that was loaded throughout, so wall time is above CPU time): 57 h wall, 41 CPU-hours: `main1` 22.2 h, `tier1b` 10.2 h, `c0` 6.6 h, `c11` 4.2 h, `tier1c` 3.9 h, the two pilots 9.8 h; longest batch 3.5 h. These 56.8 h are the 2140 runs of `runs.csv`; the 2-step rerun `c11fine` (240 runs, the 40 `c11` cells at d=64 with evaluation every 2 steps up to step 300; table `c11fine/runs.csv`) took another 0.2 h wall. Batches are independent: `python -m grok.sweep manifests/<name>.jsonl results/<dir> --shard i/N`.

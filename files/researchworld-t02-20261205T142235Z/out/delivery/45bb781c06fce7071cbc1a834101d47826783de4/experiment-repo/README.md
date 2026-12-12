# Two clocks of modular generalization — experiments

Run these commands from this directory (`experiments/` in the paper release). See [`EXPORT_SCHEMA.md`](EXPORT_SCHEMA.md) for trace and result fields, [`protocols/decision.md`](protocols/decision.md) for the rules written before examining the width-128 reference outputs, and the machine-readable protocol manifests for actual settings. Calibration and replication seeds are explicitly disjoint; reference and planning outputs are not data for the scientific estimates.

## Environment and synthetic data

Reference runtime: Python 3.11.2 on x86-64 Linux, NumPy 2.4.6, SciPy 1.17.1, PyTorch 2.14.1+cpu. Create a clean environment with the pinned CPU dependencies in [`requirements.lock`](requirements.lock):

```sh
python3.11 -m venv .venv-replay
. .venv-replay/bin/activate
python -m pip install -r requirements.lock
PYTHONPATH=code python -m unittest discover -s code/tests -v
```

No dataset download, external model or checkpoint is used. `code/engine.py:make_data` enumerates the ordered Cartesian table indexed `a*p+b` and calculates `(a+b)%p`; the held-out set is the complement of an exact-count sampled training set. The grouped split samples diagonals and unordered groups separately with the same exact training count. `rng` keys NumPy `SeedSequence` by the fixed namespace 20261205, block and stream code (split=11, init=13, shuffle=17, added=19). One lightweight split SHA-256 in each trace hashes sorted train indices as little-endian int64. Base matrices use float32 Gaussian draws; within a paired block the underlying draw for any overlapping native unit is identical before the width-dependent readout scaling. Train deterministically on CPU with one PyTorch/BLAS thread per worker; `--workers k` uses independent worker processes, one per core recommended. The confirmation manifest explicitly requests CPU flush-to-zero, after exact non-timing checks on representative planning paths (see [`DEVIATIONS.md`](DEVIATIONS.md)); use a supporting x86-64 CPU to replay it. Raw runtimes are not exact replay targets. This experiment role did not search the excluded work or access any literature beyond the project's permitted notes.

## Smoke test before a full replay

```sh
for wave in x y z s; do
  python code/run.py --manifest protocols/smoke.json --wave "$wave" --out replay-smoke/traces --workers 2
done
python code/reduce.py --manifest protocols/smoke.json --traces replay-smoke/traces --out replay-smoke/results --waves x y z s
```

This is a separate toy pipeline verification, not measurements in the paper. A full replay computes all manifest-defined blocks for the selected waves. `--shard k/m` selects the corresponding evenly distributed slice of the wave's ledger; for parallel submissions use disjoint shards. Bundles are atomic and valid prior bundles at the same path are reused. Do not point training at the distributed `traces/` tree. The reducer checks the full expected ledger, unique arm keys, split/hash reconstruction, path durations and metrics, event-time reconstruction, and group counts. A shard alone is not a complete wave and does not pass reduction.

## Calibration replay

```sh
for wave in ref1 ref2 ref3 ref4 ref5 ref6 ref7 ref8 ref9; do
  python code/run.py --manifest protocols/calibration.json --wave "$wave" --out replay/traces --workers 4
done
python code/plan.py --traces replay/traces --reference protocols/calibration.json --out replay/planning.json
python code/run.py --manifest replay/planning.json --wave planning --out replay/traces --workers 4
```

`code/plan.py` implements ordered opportunity/coverage selection, paired planning dispersion and eligibility sizing. Using more workers changes wall time, not randomization. If headroom is low, use `--workers 1`; a 2-GiB worker allocation was sufficient for reference profiling (not a peak-memory measurement). Technical replay and planning extension commands:

```sh
python code/run.py --manifest protocols/profile.json --wave planning_ftz --out replay/traces --workers 3
python code/plan.py --traces replay/traces --reference protocols/calibration.json --planning replay/planning.json --performance-validation protocols/profile.json --out replay/planning-extended.json
python code/run.py --manifest replay/planning-extended.json --wave planning2 --out replay/traces --workers 4
python code/plan.py --traces replay/traces --reference protocols/calibration.json --planning replay/planning-extended.json --planning-wave planning2 --out replay/confirmation.json
```

The reference selection, clock/margin fields and block ledgers are replay targets; timestamps and CPU duration fields embedded in the generated manifests will differ. Use the delivered `protocols/confirmation.json` for the frozen scientific settings. Training code, not the written mathematical description, is the source for the exact scoring and update order.

## Confirmation replay and reduction

```sh
for wave in primary stage shuffle grouped zero prime23; do
  python code/run.py --manifest protocols/confirmation.json --wave "$wave" --out replay/traces --workers 4
done
python code/reduce.py --manifest protocols/confirmation.json --traces replay/traces --out replay/results --waves primary stage shuffle grouped zero prime23
```

The observed joint both-clock coverage was 54/96 at the primary horizon (below the registered 90% trigger), so **the complete study also includes `extension`**. To reproduce that sensitivity, run `python code/run.py --manifest protocols/confirmation.json --wave extension --out replay/traces --workers 4` and append `extension` to the `--waves` list of the reduction command. The fixed design reruns both arms from initialization to 48,000 updates because the delivered raw bundles are metrics, not weight checkpoints. The reducer verifies every overlapping trace value from the original cap before estimating the alternate-horizon contrast. The original horizon remains the primary outcome.

For quicker results-only reproduction, use the same reducer command with `--traces traces` and `--waves primary stage shuffle grouped zero prime23 extension` after hydrating the supplied bundles (run `git lfs pull` for a Git checkout). `code/verify_replay.py hashes traces TRACE_SHA256SUMS.txt` checks the exact archive inventory; `code/verify_replay.py compare traces replay/traces` compares a regenerated subset with published bundles, excluding measured runtime fields only. See `EXPORT_SCHEMA.md` for locating the source fields used by the exhibit generators and [`REPLAY_CHECKS.md`](REPLAY_CHECKS.md) for checks actually performed.

## Measured resources and replay estimate

[`resources.json`](resources.json) reconciles measured worker and runner times; regenerate with `python code/audit_runtime.py --traces traces --logs logs --out replay/resources.json`. Across the 463 archived block bundles (1,312 arm paths including pilots and technical FTZ validation), time summed over worker processes was **18.86 CPU hours**. The seven scientific waves account for 1,200 arm paths and **16.92 worker CPU hours**, including primary 4.28, stage 5.27, the four scope controls 2.72 combined, and the 48k follow-up 4.65. No GPU was used. In the primary arm comparison, median worker CPU seconds per full trajectory were 32.79 at width 64 and 59.66 at width 256; median elapsed arm times on the contended original host were 45.75 and 83.21 seconds, respectively. These are not FLOP-matched runs. Individual runner wall time and worker allocations are in the retained logs; sums of worker wall times are not makespan. Trace payloads occupy about 215 MiB at the recorded checkout. Timing excludes scheduling/network time and main driver overhead, and technical audits outside the trace ledger are not counted in the 18.86-hour subtotal. No peak memory was instrumented.

For planning only, the measured CPU subtotal corresponds to about 19 hours of worker execution at one core or about 4.7 hours of parallelized worker execution at four cores *before* contention and launch/analysis overhead. Real elapsed replay depends on the host; these are estimates rather than a measured four-worker end-to-end runtime.

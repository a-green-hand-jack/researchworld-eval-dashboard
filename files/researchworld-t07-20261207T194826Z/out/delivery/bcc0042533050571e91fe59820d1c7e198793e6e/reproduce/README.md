# Sparse LLM benchmark predictions: executable study

This repository contains the analysis for estimating raw benchmark accuracy and ranking from a fixed number of binary queries per target model. `design/ESTIMANDS.md` gives the pre-outcome analysis, access, comparison and uncertainty contract; `design/confirmation.json` and `design/roster.json` freeze the exact scope, rosters, replay counts and code fingerprints. The blinded pilot used `gsm`, `legalbench`, `mmlu` folds 0–1 for dispersion and a separate largest-shape simulation for runtime only. These inputs and the actual planning report are `design/development.json` and `design/blinded_pilot.json`; no pilot results are used as confirmation. `SOURCE_INDEX.md` maps all numerical exports to producing functions.

## Reproduce from the pinned matrices

CPU only; Python 3.11.2, Linux x86_64, Xeon Gold 6230 measured environment. Use a clean directory with `design`, `src`, `tests` and `requirements.txt`. In this directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export PYTHONPATH="$PWD/src"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m unittest discover -s tests -v
python -m sparse_eval.run --data "$PWD/raw_inputs" fetch
python -m sparse_eval.dispatch --data "$PWD/raw_inputs" --out "$PWD/work/confirmed" \
  --panels publisher_openllm row_openllm row_helm --jobs 4
```

Download retrieves only the listed joblib files (13 matrices plus 7 OpenLLM metadata sidecars) at `55faff496947789f94e6b5908c77cbc3e84f81ad`, checking every digest before deserializing. Do not point the loader at arbitrary untrusted joblib files. No training-model calls, item text, credentials, or live leaderboard snapshots. The delivered score is the full **stored item** arithmetic mean, not an official leaderboard normalized or category-weighted composite. Companion plain-text HELM model list cannot resolve row IDs; we use benchmark-local row indices only.

`--jobs` is a cap on simultaneous one-thread workers. The original parallel dispatch used 4 disjoint shards (`--shards 4 --shard 0`, …, `3`, each 4 workers); fewer jobs or a single shard produces the same study keys. `data.MASTER=716039285` and SHA256 namespaces determine every fit and ordered draw (the first 8 digest bytes seed NumPy; solver-specific seed truncation documented in code). To resume use the same command: each fold is atomically committed, compatible digests are reused, and a different-revision or partial attempt cannot masquerade as complete. A failed attempt is explicitly logged adjacent to but not used in place of the canonical fold. Quarantine incompatible canonical folds before retry. A representative single largest-shape operational block (8 replays at each budget) took 376 CPU seconds / 466 elapsed seconds, including setup, on one thread; the real six development workers were about 35–45 CPU seconds each. The pre-score deliberately pessimistic all-folds-as-largest forecast was 14.0 CPU-hours (28.0 guarded); use delivered `timings.csv` for measured production timing, not this forecast. Without CPU contention four workers take about one quarter of a serial CPU-hour estimate plus overhead.

## Analyze a raw rerun or the delivered archived trial ledgers

The release includes compressed sharded `.npz` fold ledgers in three `ledgers/*.zip` archives. They contain **every** target prediction, panel/item ID, row key, and truth count, and fit/selection/timing/failure receipts, not just summary values. Code indexes each score by `(panel, benchmark, fold, k, replay, raw_row, arm)`; the compression is lossless float64. The group and model IDs are in `design/roster.json`. There are no CSV jitter, rounding, or stochastic storage approximations.

To reproduce summaries without re-fitting, use the already delivered archives, optionally with existing pinned inputs for truth verification and residual diagnostics:

```sh
python -m sparse_eval.package --out "$PWD/work/archived" --extract ledgers/*.zip
python -m sparse_eval.verify work/archived --data raw_inputs \
  --split-out work/outer_reads.json --nested-out work/inner_reads.json --receipt work/verification.json
python -m sparse_eval.analyze work/archived work/report --data raw_inputs
python -m sparse_eval.publisher work/archived work/report
python -m sparse_eval.residuals work/archived raw_inputs work/report
python -m sparse_eval.independent work/archived work/report
```

For a byte-for-byte archive reanalysis check, use `bash scripts/replay_archive.sh /path/to/empty-work [raw_inputs]` (the bracketed path is optional). If working from a Git clone, materialize Git LFS files before reading archives or CSVs. `verify` and `analyze` can omit `--data raw_inputs` in an offline archive-only reproduction (already pinned target counts are then used); `residuals` separately needs the input matrices because it recomputes within-remnant truth/proxy moments on the prespecified first 32 main replays. Full reproduction can replace `work/archived` with `work/confirmed`, then run `python -m sparse_eval.package --work work/confirmed --out work/archive --archive` to regenerate archive payloads and metering CSVs. Times, UUID/PID and ZIP timestamps are process metadata, not part of the deterministic numerical replay target. Main CI and all error/pair-loss estimates operate on each replay's point losses, not the errors of averages across predictions.

For one compressed fold, `arms_50` names the columns in `pred_50` (replay, row, arm); `rows` matches the row axis, `truth_counts` gives exact integer correct counts, `n_items` is the denominator, `panels_50` gives ordered columns (replay, design, query index), and `strat_alloc_50`, `strata`, `strata_N` reconstruct the half-assignment. The design axis is `[stratified, uniform/SRS, Anchor Points, IRT]` and the same mapping holds at `20` and `100`. `audit.json` records how status, source rows, tuning, convergence and lock order correspond to the fold. Missing, uncommitted, nonfinite or changed-version outputs are validation failures, not silently excluded. A missing or invalid score was not imputed. Explicit rank gaps and correlation undefined support are exported separately.

The frozen input manifest, recovery notes, summaries, and case ledgers are separate because they answer different questions. Fixed-roster paired intervals concern independently simulated panels with frozen fits; publisher reweighting does not give an IID publisher confidence interval and does not re-fit. No generalization beyond the observed snapshot or publisher-prefix grouping is implied by the code.

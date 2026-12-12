# Reproduce the equal-query benchmark study

This directory is the analysis artifact (`analysis/` in the paper repository). Read `CENSUS.md` for actual matrix, identity and lineage coverage; `PROTOCOL.md` for the locked experiment; `OUTPUTS.md` for per-case semantics and the producer-to-display handoff. `RUN-NOTES.md` records actual executions and deviations. No model generation, GPU, external inference service, score matrix inferred from the live leaderboard, or repository clone of the data provider is required.

## Inputs and environment

Run the commands below from this directory. A shell with `python` (CPython 3.11.2 in the reported run), sufficient disk, and CPU packages is required. Linux x86_64 is the reported platform. The paper repository contains the complete artifact including `analysis/cases/`. In a Git checkout of the delivered version, run `git lfs pull -I 'analysis/**'` from the repository root to hydrate cases and summaries (~1 GiB). For published display tables only, use `git lfs pull -I 'analysis/summaries/*'`; those objects total about 12 MiB. The experiment repository mirrors the source and verified summaries but not the bulk raw case archive. Source check and split generation can be replayed from pinned bytes, independently of the supplied outputs.

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python code/acquire.py /path/to/pinned-data
python code/cohorts.py /path/to/pinned-data --out /path/to/census-replay
python code/preflight.py
```

The download script reads the named 13 score `.jbl`s, 7 `*_models.jbl` sidecars and 2 global model lists only, from `benchmark-prediction` commit `55faff496947789f94e6b5908c77cbc3e84f81ad`. Upstream binary extracts come from Open LLM Leaderboard and HELM; no comparison uses native score composites or a live upstream snapshot. Frozen task `data.md` describes the packaged data and source repository as MIT-licensed (Guanhua Zhang and Moritz Hardt); this artifact fetches those data rather than redistributing them. The script verifies SHA-256 before using joblib payloads; do not substitute untrusted joblib files. Extra path `/path/to/census-replay` should match `census/` byte-for-byte in this environment. Normal replay does not fetch additional metadata; the optional metadata scripts are for audit only, not reproduction. See `CENSUS.md` for provenance and exclusions. Core numeric and read/write dependency versions are pinned in `requirements.txt`.

## Fit, predict, summarize and check

Start each full replay in a fresh output path. CPU `--cpus` is process fan-out; numeric kernels use one thread per worker in the recorded multi-process run. The five independent `--benchmark` shards in `RUN-NOTES.md` can also run concurrently, with non-overlapping benchmarks and distinct `--label`s in a shared fresh root. No run can be restarted based on observed effects. `--resume` is only for same-config interrupted cell work, skips completed cells and replaces unfinished cell files if needed. `--benchmark`, `--regime` and `--cohort` permit reproducibility spot checks, not partial substitutes for the full study. The summaries refuse to silently aggregate incomplete benchmark grids.

```sh
python -u code/batch.py /path/to/pinned-data /path/to/cases-replay --cpus 8
python -u code/summarize.py /path/to/cases-replay /path/to/summaries-replay --blas 2
python -u code/verify.py /path/to/pinned-data /path/to/cases-replay /path/to/summaries-replay /path/to/checks-replay.json
# Optional independently fitted, full-horizon replay of all k in one exact task cell:
python -u code/batch.py /path/to/pinned-data /path/to/mmlu-replay --benchmark mmlu --regime id_row --cohort 0
# Add --replay /path/to/mmlu-replay to the verification command to compare all arrays.
python code/measurements.py /path/to/summaries-replay /path/to/checks-replay.json /path/to/MEASUREMENTS-replay.md
```

The full grid is 135 outer folds × 4 budgets, with an independent 256-draw planning stage and a per-cell production count (256–2048). In each case the held-out predictions and realized item indices are reproducible from the pinned row IDs, fitted designs, and domain-separated fixed seeds (base 2026120513; defined in `cohorts.seed`, `fit.rng`, `fit.priorities`). Fitted weights/estimates can differ slightly if BLAS/library versions or CPU architecture differ; use the pinned environment for exact numerical comparison. `preflight.py` uses synthetic examples only to check invariants, not to claim experimental evidence. `verify.py` independently reconstructs the unique-query sets and selected statistics from the raw arrays over the complete horizon, including the last panels. It also rechecks the true-gap bins, exact SRS target and gap MSE references, and point-estimate and support aggregation from cohorts to benchmarks to macros. Summary files bind the raw outputs and measurement provenance by checksum. To check the hydrated delivery without a refit, run `python -u code/verify.py /path/to/pinned-data cases summaries /path/to/recheck.json` from `analysis/`. To reproduce the independent fresh-fit replay as well, add the optional `--replay` path above. Conditional Monte Carlo uncertainty and held-out group sensitivity answer different questions; use the same scope and denominator as the named table/statistic.

## Plot/table inputs

Use `census/census.json` for data coverage (Table 1); `summaries/{paired_effects,rank_headline,absolute_metrics,deletion_sensitivity}.parquet` for headline effects and absolute scores/ranks; `summaries/{exact_mechanisms,pilot_overlap,policy_choices}.parquet` for paid-pilot/centering diagnostics; `summaries/{gap_pairs,gap_pair_effects,exact_mechanisms}.parquet` for measured pair inversions/ties and exact gap MSE. See `OUTPUTS.md` for units, definitions, uncertainty and all keys. The delivered figure-producing scripts and their placement are documented by the presentation owner; do not infer metrics from PDF labels. Inner tuning and planning values are not outer results.

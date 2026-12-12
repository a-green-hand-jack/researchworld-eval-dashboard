# Reproduce the whole-benchmark panel study

This directory is the analysis entry point. [`PROTOCOL.md`](PROTOCOL.md) specifies the design locked before outer scoring; [`SCHEMA.md`](SCHEMA.md) ties paper displays and release data to the actual computing functions. [`RESULTS.md`](RESULTS.md) is the analysis handoff, not the manuscript. [`AVAILABILITY.md`](AVAILABILITY.md) defines the explicitly post-lock availability diagnostic and its scope. Audit the full per-case scores, panels, masks, fits and inference rather than extracting points from the PDF.

## Full CPU reproduction

Use Python 3.11 (measured on CPython 3.11.2/x86-64 with NumPy's OpenBLAS 0.3.31.188.0), `bash`, `curl`, `sha256sum`, GNU `tar`, and the pinned Python dependencies. The workflow downloads roughly 390 MiB, streams the source tarballs without extracting model result contents to disk, and uses under 0.6 GiB of additional workspace including both per-case replays (under 1 GiB including a local copy of the delivered compressed case archive; excludes environment and VCS copies). No GPU, model execution, private endpoint, or paid API is needed.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
bash reproduce.sh ./reproduction 4
python verify.py results reproduction/results
```

`download.sh` pins and checksum-verifies the source archives (`MTEB results 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`, `MTEB catalogue 5a83aafe4e7140d0606b96f59448c704f31dbf76`, and `OLL v2 contents 9c09a7cae43334062a82cb164f2ef255013dafa2`). The primary archive is `embeddings-benchmark/results`, not model weights or raw benchmark examples. Extraction uses the pinned MTEB catalogue's English v2/test task definitions, explicit subset/dataset/metric rules and source metadata. OLL raw metrics come from the pinned evaluation export, with protocol documentation from [the leaderboard's v2 documentation](https://huggingface.co/spaces/open-llm-leaderboard/blog) and [lm-eval's leaderboard task documentation](https://github.com/EleutherAI/lm-evaluation-harness/tree/main/lm_eval/tasks/leaderboard), not rerunning contemporary tasks on historic checkpoints.

The runner fixes NumPy/BLAS threading and hash seed, builds score matrices and grouping audits, runs training-only planning and method unit checks, runs separate main and sensitivity outer fits, then validates and aggregates cases. Entry points and args (all flags also in the shell driver):

```bash
python prepare.py --raw reproduction/raw --out reproduction/work
python cohort.py --raw reproduction/raw --work reproduction/work
python checks.py --out reproduction/outputs
python run.py mteb --work reproduction/work --out reproduction/outputs --planning
python run.py oll  --work reproduction/work --out reproduction/outputs --planning
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run.py mteb --work reproduction/work --out reproduction/outputs --workers 4
# Also run: oll mteb_documented mteb_broader mteb_version118 oll_documented oll_broader
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python summarize.py --work reproduction/work --outer reproduction/outputs --out reproduction/results
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python availability.py --work reproduction/work --outer reproduction/outputs --out reproduction/results
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python review_supplement.py --work reproduction/work --results reproduction/results
```

`SEEDS=(1701,1702,1703)`; sensitivities use only the first seed. See `splits.py`, `run.py` and `checks.py` for named rotation/random-panel/cross-validation/synthetic seeds and `summarize.py` for 4,999 paired resamples (seed 82161). These are deterministic fits given version, input order and BLAS; machine-dependent runtime fields are not expected to match and floating-point summaries can differ at insignificant rounding digits. A fresh CPU replay from the checksummed source files matched all 15 locked output tables/data summaries outside runtime telemetry. All 110 numerical per-fit `.npz` bundles matched byte for byte; their JSON fit/index metadata matched after removing timings. `cases/CASE_SHA256SUMS` gives the measured reference hashes (optional strict check: from within `reproduction/`, run `sha256sum -c ../cases/CASE_SHA256SUMS`). `verify.py` instead checks science outputs within numerical tolerance. Timings in `results/cohort.json` are actual parallel job wall time and summed per-fit wall times on one BLAS thread per worker (not measured evaluation-task runtime or estimated saved GPU hours). MTEB fit replay measured 28.9 s wall on five workers (142.4 s summed fit elapsed time), OLL 9.4 s wall on five workers (45.1 s summed fit elapsed time), and final summary validation 55.3 s on one CPU; see logged per-fit arrays and `scorer_runtime.json`. MTEB and OLL fit jobs were provisioned with 4,000 MB and 3,000 MB memory caps, respectively; the reducer had 4,000 MB. The independent 4-worker replay had a 6,000 MB cap. These are resource caps, not measured peak RSS. Allow a few minutes after download on 4 cores (planning estimate, not an exact benchmark). Upstream download throughput is separate. If packages are already in the environment, skip venv creation and installation.

## Case evidence and licensing boundaries

* `results/` contains aggregate measured results for both cohorts and family microdata for MTEB. After cloning, run `git lfs pull` if bulk artifacts are represented by LFS pointer files.
* `cases/mteb_cases.tar.gz` contains **all executed MTEB case arrays** (main and three sensitivities), compatible MTEB truth/row/task metadata, exclusion and lineage audits, and planning/synthetic outputs. Paths inside the archive are `work/` and `outputs/`. Extract into a new directory with `mkdir -p audit && tar -xzf cases/mteb_cases.tar.gz -C audit`; re-run `python summarize.py --work audit/work --outer audit/outputs --out audit/results --cohort mteb mteb_documented mteb_broader mteb_version118`. Use the SHA-256 in `cases/SHA256SUMS` if verifying a downloaded artifact. The pinned MTEB results provenance specifies CC0-1.0; MTEB benchmark corpora and model weights are not redistributed. Archive metadata can refer to such sources without including their content.
* `cases/mteb_availability.tar.gz` contains the additional 20 post-lock MTEB test-fit bundles. They use the original cohort/rows and base fit records from `mteb_cases.tar.gz`. See `cases/AVAILABILITY_CASE_SHA256SUMS` for strict per-fit checksum validation from a reproduction root. To rebuild the supplement from the main MTEB archive without recreating OLL, use `OPENBLAS_NUM_THREADS=1 python availability.py --work audit/work --outer audit/outputs --out audit/results --cohort mteb mteb_version118`. The full driver additionally verifies equality of the two model-risk selectors on all 90 complete OLL fit-rotations without distributing OLL cases. The diagnostic rerun from independently regenerated fit inputs matched all four added scientific output files and all 20 added case arrays.
* The pinned OLL data card does not state a dataset licence (the per-model Hub License column does not license the table). The package provides fixed source retrieval and complete OLL case reconstruction, not redistribution of raw scores, rows, individual-family losses, or potentially identifying per-case aggregates. The same driver produces them in local `reproduction/work/`, `reproduction/outputs/`, `reproduction/results/`. Paper tables using OLL are aggregate statistics only.
* All experiment endpoints use observed archived truth only. No unlogged benchmark truth, online acquisition error, prompt-level information, model-size or test-lineage calibration entered prediction. The missing-return scenarios are replay experiments, not executions of actual new benchmarks. Equal task-count budgets are not equal resource prices. Historical source limitations, grouping proxies, and finite fixed-fit intervals apply.
* Access was restricted to specified leaderboard snapshots, their metric/protocol documentation and task catalogue. No prohibited research or derivative source was sought, read or used by the analysis workflow. Attempts at two dated/different OLL blog shortcut URLs returned HTTP 404; the actual linked OLL v2 docs and task harness page were obtained from the sources above. None of these failed lookups produced score results. An in-development stricter aggregation invocation failed on a syntax typo and was restarted with the same outer predictions; no leaderboard refit, endpoint change or value-based exclusion followed. A duplicate verification launch after a client timeout was stopped; the already-running replay finished and was checked against the released results. The first working reducer warned on empty seed×support slices; later reducer skips nonestimable strata for seed summaries and keeps the primary endpoints unchanged. Decoder candidate nonconvergence at 200 iterations is recorded in `results/decoder_tuning.csv` and complete fit JSONs; capped fits followed the locked rule rather than dropping rows/trials. The selected rank-one and tuned low-rank outer refits all met the locked convergence check.

## Rebuild the review supplement without refitting

The post-lock operational comparator extract, simultaneous-band construction sensitivity, and paired diversity contrasts are generated by `review_supplement.py`. After extracting the main MTEB case archive as above, run `OPENBLAS_NUM_THREADS=1 python review_supplement.py --work audit/work --results results --out audit/review`. This reads saved sufficient statistics and the MTEB cohort mapping; no OLL family records, case refits, or primary-result changes are needed. All three tables also reproduced from the independent full CPU replay.

## Use the method independently

Fit a panel on the entire historical matrix *after* validation, without a held-out cohort:

```bash
OPENBLAS_NUM_THREADS=1 python deploy.py fit reproduction/work/mteb_scores.parquet panel.json \
  --groups reproduction/work/mteb_cohort.parquet --policy transfer_tail -k 4
# returns.json: map from any of the chosen probe names to [0,1] scores in the history transform;
# absent keys or null mean that the probe score was unavailable.
python deploy.py predict panel.json returns.json
```

The selected tasks can be handed to an evaluator before any scores for a new model are seen. The inference entry point rejects non-panel score inputs, refills no slots, and outputs one prediction per unqueried task. The fit/predict example was also exercised directly from the released MTEB case archive, with `{}` as the empty-return input. Production models or a fitted full-history panel are not used for retrospective accuracy evaluation.

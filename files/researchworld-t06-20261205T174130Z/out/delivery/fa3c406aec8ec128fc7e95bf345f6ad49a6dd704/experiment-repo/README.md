# Fixed-schedule Bradley–Terry reversal audit

Reproducible CPU experiments for archived Arena-55k crowd preferences, MT-Bench human judgments and GPT-4 pairwise judgments. This audits a fixed local reconstruction of the releases, not the live platforms. Minimum reversal budgets, exactly-k random changes and bootstrap sampling each answer different questions. See [DESIGN.md](DESIGN.md) and [EXPORTS.md](EXPORTS.md) before using the evidence.

## Reproduction

Run from this directory (`experiment/` in the paper distribution). Tested with CPython 3.11.2 on Linux x86-64, CPU only; `curl`, Bash, Git LFS (for checked-in derived tables/arrays). Downloaded raw inputs total about 177 MiB and are never shipped. Data sources, pinned versions, attribution/license and SHA-256 are in `fixedbt/inputs.py` and regenerated `results/inputs.json`; the source comparison records are placed under local `data/` by the acquisition script. Data without usable voter or protocol identifiers are not imputed.

```bash
# On a fresh clone; fetch derived data referenced by LFS.
git lfs pull
cd experiment  # omit in the standalone analysis repository
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# Reproduce the packaged scope, then compare regenerated and packaged evidence.
# Four single-threaded workers for the parallel full run; no GPU or paid API.
mode=$(.venv/bin/python -c 'import json; from pathlib import Path; m = json.loads(Path("results/manifest.json").read_text())["mode"]; assert m in {"core", "stochastic", "full"}, m; print(m)') &&
  MODE="$mode" SHARDS="work/replay-$mode" RESULTS="work/replayed-results-$mode" \
    PYTHON=.venv/bin/python bash reproduce.sh &&
  .venv/bin/python -m fixedbt.verify --results results \
    --against "work/replayed-results-$mode" --manifest-only
```

The full manuscript uses `mode=full`; a stochastic-only interim archive uses `mode=stochastic`. Reproduce and compare each archive from its own checkout: a full replay cannot be compared to a stochastic-only manifest. `MODE=core` runs both ridges on all native and matched reference panels plus the joint inconsistent-tie exclusion; `MODE=stochastic` adds all primary noise and native bootstrap rows. `MODE=full` (also the script default if invoked directly) adds expert panels and paired question-block replicates, with exact enumeration caps specified in `DESIGN.md`. The commands above separate work paths by mode. Complete shard outputs are reused on restart; use a fresh `SHARDS` path for an independent regeneration and an empty `RESULTS` directory to avoid stale tables. `results/runs.json` has the full shard settings and individually measured elapsed/process CPU seconds; sums of wall times for overlapping jobs are **not** end-to-end elapsed time. The core, noise and native bootstrap stages took about 5.3, 2.2 and 0.3 minutes of elapsed time, respectively, on the production worker (queue wait excluded). The four parallel variation pipelines took about 23–41 elapsed minutes each, including all 100 fixed-schedule panels and 1,000 paired question draws across their respective shards. Production stages used about 1.71 process CPU-hours in total; queueing, figure rendering, development checks and the independent core replay are excluded. Each exact/variation attempt has a documented cap. Final paper figures and tables use the provenance map supplied by the figure/table analysis. All result files, including case-level evidence behind the manuscript, are keyed in `EXPORTS.md`.

Useful independent steps:

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python -m fixedbt.inputs
.venv/bin/python -m unittest -v fixedbt.test_audit fixedbt.test_exports
.venv/bin/python -m fixedbt.verify --results results
```

`verify` checks artifact SHA-256s and independently re-parses/re-fits all core original and witness profiles (cold starts for witness and constrained fits), comparing signs and values within residual buffers. It does not repeat every randomized or calibration search; the `reproduce.sh` path does. The final comparison command above verifies both manifests and compares the scientific fields (exact categorical/integers; floats within `atol=1e-8, rtol=1e-10`), excluding timing and run metadata. Timings and exact gzip hashes of timing-bearing files are not expected to be invariant across hosts. A solver attempt unsure of a sign, an unanalyzed exact-search profile, and an impossible crossing are distinct. The exactly-k direct-witness cross-check in `supplement/exact_noise_support.csv` is separate from the randomized experiment and can be re-run with `python -m fixedbt.exact_noise_support --out work/exact_noise_support.csv`. The paired influence-effort read-back requires no new fits; run `python -m fixedbt.paired_effort --out work/paired-effort` to produce the per-case and summary CSVs in `supplement/`.

LLM assistance was used for coding, research planning and documentation. Sources accessed for data were only the pinned listed releases. No withheld study or references to it were sought or encountered by this analysis role.

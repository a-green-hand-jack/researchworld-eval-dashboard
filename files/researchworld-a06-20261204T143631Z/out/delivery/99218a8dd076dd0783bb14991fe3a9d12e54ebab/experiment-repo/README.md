# Replication: locked-winner benchmark reporting

This directory is the analysis delivery: executed protocol, inference and statistical code, model answers, complete per-case computations, and numeric summaries as runs are validated. `LOCK.md` is the pre-main design; `EXECUTION.md` records validation, implementation choices and deviations; `SCHEMA.md` defines joins, units, indexes, scopes and summary columns. Synthetic cases and actual model answers are stored separately, and nothing in the model's training history is inferred from the word *fresh*.

## Install and inspect

Executed on Linux x86-64 / Python 3.11.2 with the CPU versions in `requirements.txt`. `fetch.py` pins the Hugging Face TIGER-Lab/MMLU-Pro revision and official Qwen2.5-0.5B-Instruct GGUF (Q4_0); pins and verifies supplied data and model files by SHA-256; and fetches llama.cpp b6500 (a7a98e0f) plus local `libgomp`. It needs network, `curl`, and Debian `dpkg-deb` (only to extract a verified runtime to the asset tree, not system-install). Recovery also uses Linux `taskset` for affinity within assigned CPUs. No model answer or benchmark outcome is downloaded. Git LFS is required to fetch the delivered per-case files. Run from this directory:

```sh
python3 -m venv env
. env/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -v test_stats
```

To reproduce analysis and paper aggregates using **delivered** answer/case files (several minutes depending on CPU), first run `git lfs pull` at the repository root, then:

```sh
python3 verify_real.py generated/predictions.jsonl.gz cases/real
python3 summarize.py /tmp/review-summary cases/real cases/synthetic_calibration \
    --mechanism cases/synthetic_mechanism
```

CSV output may vary in last rounding digits across BLAS/platform builds; the exact integer decision counts and deterministic accuracy identities for the same answer panel should match. `SCHEMA.md` maps each quantitative family to the report/transfer/allocation computing code and complete cases. The paper's figure/table reproduction index maps those files to the presentation generators. `generated/inference_runs.json` and `results/inference_cost.json` are measured inference accounting, not computed by the summary command.

## Rebuild the real answer matrix from public weights and benchmark

```sh
python3 fetch.py assets
python3 panel.py assets --ids /tmp/locked-ids.csv
cmp panel_ids.csv /tmp/locked-ids.csv
export LD_LIBRARY_PATH="$PWD/assets/libgomp/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OMP_NUM_THREADS=4
python3 -u infer.py assets runs/validation.jsonl --split validation --per-subject 5 --check-cache
for i in 0 3; do
    python3 -u infer.py assets "runs/main_$i.jsonl" --threads 4 --slots 8 --shards 6 --shard "$i"
done
python3 - <<'PY'
import json
import subprocess
# Rebuild only the complete prefixes from the six interrupted four-thread files.
with open('generated/recovery_plan.json') as f:
    plan = json.load(f)
for part in plan['interrupted']:
    if not part['retained_batches']:
        continue
    subprocess.run(['python3','-u','infer.py','assets','runs/'+part['checkpoint_file'],
                    '--threads','4','--slots','8','--shards','6','--shard',str(part['original_shard']),
                    '--batch-ids',','.join(map(str,part['retained_batches']))], check=True)
PY
for i in 1 2 4 5; do
    python3 infer_recovery.py assets generated/recovery_plan.json runs/recovery "$i"
done
python3 pack_predictions.py assets runs/generated runs/main_?.jsonl runs/main_?_p?.jsonl runs/recovery/recovery_?_?.jsonl
# The packer writes inference_cost.json under its output directory; the release
# places a copy in results/ alongside the replay summaries.
```

The two full original shards, retained prefixes and recovery jobs can be run separately. Recovery uses up to five one-thread workers per original shard and is safe to run with fewer CPUs in waves. See `EXECUTION.md` and `generated/recovery_plan.json` for the actual computation, which kept only verified complete sequence batches from six interrupted jobs and excluded two earlier abandoned files. The reproduction commands above regenerate the retained prefixes as finite completed runs, so their new per-process logs are available to the packer. To pack original interrupted outputs yourself, pass `--checkpoint-manifest generated/recovery_plan.json` with its retained JSONLs; the released merged prediction file already includes exactly those rows. Compute investment: official validation pilot was ~4 minutes on four assigned CPUs; the wall span and process CPU of completed main decoding are in `results/inference_cost.json`, and its original host was shared so elapsed timings may vary. To resume an interrupted inference command, keep its complete *sequence batches* and pass `--resume` with otherwise identical panel/shard flags; quarantine a partial batch first. The released runs retain complete cost accounting; after a new interrupted run, separately record and distinguish partial process timing from the resumed (successful) command. A different CPU backend may change close-logit ties. Use delivered answer records for a bitwise-identical scoring input independent of CPU inference.

## Refit all analysis replays from that answer matrix

The following commands regenerate complete case sets; use separate output directories to preserve the shipped artifacts. `analyze_real.py` runs the first three (real) stages as seven tracked tasks with a timing ledger. Seed constants and permutations are in `replay.py` and `simulate.py`. `replay.py` is threadpool-limited to one BLAS thread; primary shards can be launched on separate CPUs. Synthetic calibration settings and mechanism settings can likewise run in parallel.

```sh
mkdir -p runs/recomputed/{real,synthetic_calibration,synthetic_mechanism}
for i in 0 1 2 3; do
    python3 -u replay.py runs/generated/predictions.jsonl.gz runs/recomputed/real primary --shards 4 --shard "$i"
done
python3 -u replay.py runs/generated/predictions.jsonl.gz runs/recomputed/real grid
for half in half_a half_b; do
    python3 -u replay.py runs/generated/predictions.jsonl.gz runs/recomputed/real "$half"
done
for s in homogeneous_tied heterogeneous_tied rare_tied small_strata_tied poor_transfer_tied heterogeneous_margins; do
    python3 -u simulate.py calibration "$s" runs/recomputed/synthetic_calibration
done
for rho in 0 .6 .95; do
    for margin in 0 0.01 0.08; do
        python3 -u simulate.py mechanism "$rho:$margin" runs/recomputed/synthetic_mechanism
    done
done
python3 -u simulate.py mechanism duplicate runs/recomputed/synthetic_mechanism
python3 summarize.py runs/recomputed/results runs/recomputed/real runs/recomputed/synthetic_calibration \
    --mechanism runs/recomputed/synthetic_mechanism
python3 verify_real.py runs/generated/predictions.jsonl.gz runs/recomputed/real --summaries runs/recomputed/results
```

Expected CPU analysis time is minutes per calibration set (six on six cores in parallel took about 1.7 minutes of per-process wall time in our environment), and under an hour for all inference-free analysis on a modern multicore CPU. Do not substitute a short smoke-test `--reps` run for the full experiment. `test_stats.py` exhaustively verifies small integer allocation, hypergeometric inversion, paired design variance and the sealed-report access pattern. There was no encounter with the excluded literature specified in the task materials during experiment code/data work.

# Development-only isolation and parity receipts

`read_trace.json.gz` is actual instrumented membership access from `grok.split_trace` (p=7, block 1001, short 80-update worker exercise, not part of the result). It covers 400 gradient batches and 134 held-out metric reads. The 1,340 evaluation memberships are repeated checkpoint/arm reads, **not** independent units. Every gradient batch used exactly the assigned fit IDs and the correct arithmetic labels. The external split checker is a strict chronology check per checkpoint and does not model repeated held-out scoring interleaved with training; `grok.selftest` independently perturbs the held-out labels and checks unchanged training scores, fit/attachment decisions and terminal trained tensors/state hashes. These tests do not claim to instrument every production gradient. The release structural audit verifies actual production split arrays, our same-prime nesting contract and the complete set of score/rate and clock/contrast keys against the planned producer revision.

Run from `analysis/` in the pinned environment, with no harness tools. The checker is specific to this frozen fixture. It checks the archived trace and the exact historical negative-control edit; the optional regenerated read trace is checked separately.

```sh
set -e
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p work
SCRATCH=$(mktemp -d work/split-audit.XXXXXX)
python3 scripts/check_fixture_reads.py development/verification/read_trace.json.gz \
  --write-injected "$SCRATCH/read_trace_bad.json"
rc=0
python3 scripts/check_fixture_reads.py "$SCRATCH/read_trace_bad.json" || rc=$?
test "$rc" -eq 1  # expected finding: fit may not read evaluate unit '1'
python3 -m grok.split_trace "$SCRATCH/read_trace.json"
python3 scripts/check_fixture_reads.py "$SCRATCH/read_trace.json"
python3 -m grok.selftest
```

The first and regenerated checks should exit 0 with 134 scopes and 1,340 evaluation memberships; the injected check should exit 1 in `fixture-score-006/latest_executed_training_read`. This injection appends an evaluate ID to the first logged fit read, with no change to actual training. The archived original trace and injection have respective decompressed/plain SHA-256 `4db8963168acecd50758000113a7d0e6d2321f9058dffcb2dd224c438303677f` and `13c296a0f280b82f7c5ce8e75ab2ed7ace63e635472e2aa567aa3181130f1aad`. The two original `read_trace_*` verdicts record the historical harness helper (SHA-256 `00c26a56ad983913ae8cf041cadc517b1b50117462963283d3e9b0244d8f844e`); it is not a dependency. For worker termination and invalid graft fixtures, see `plans/confirmation-analysis-amendment-01.md`.

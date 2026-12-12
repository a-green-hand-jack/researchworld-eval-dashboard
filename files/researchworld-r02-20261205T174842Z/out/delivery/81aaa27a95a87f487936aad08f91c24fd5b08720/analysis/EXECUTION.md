# Execution and deviations log

## Blinded sizing and locked run

The sizing and resource forecast were committed in `production.json` before production or oracle estimates were inspected. Retained `pilot/w*/blind.json` files contain centered standard deviations only; `pilot/w*/complete.json` contains measured resources and their digests. The sizing critical value and exact 60-component requirements are recorded in the freeze, not used as the final interval critical value. The largest requirement was 2,908 outer replicates from the nonproduction pilot; the prespecified cap binds at 2,048 per world. This does **not** certify the achieved aggregate or paired widths; the reducer evaluates them directly.

The pilot completed all six independently generated 32-replicate blocks in the foreground with one software thread per block, using the sandbox's existing CPU allocation. This was the short prerequisite for the production freeze; its earlier resource submission `job-ceeb8ef07a` was stopped while still queued, without starting or emitting cases. Across the six blocks, observed process CPU time was about 16.8 s and the sum of the reported stage wall times was about 36.3 s, excluding interpreter start times and orchestration. No signed gains or losses were reviewed when sizing. The CPU forecast in `production.json` includes margins and an explicit two-hour reserve, not measured consumption.

Before oracle results were read, the coarse-only original job `job-29b5d0737d` was canceled while queued (no runs). The superseding exact-search oracle job `job-9d6688ea2b` uses disjoint coarse/fine draw namespaces (401, 402), 2^18 and 2^22 draws per law and face, one CPU, and a 4 GiB requested allocation; RSS is measured separately in its completion marker. It tests the `.005` width goal without adaptively selecting a precision from the directional results.

## Production submissions

All production files use namespace 202, independent outer IDs `[0,2048)` within each world, the same scale across all worlds and no dropped axes. Each job requested one CPU and 3 GiB of memory, one BLAS and OpenMP thread, no GPU. Jobs are independent by world. The first multiple-submission shell timed out after it reported registrations for worlds 0 and 1. An immediate reconciliation did not yet show world 2, so a fresh-path retry was submitted. The scheduler later showed both registrations: the original (`job-c1a81e21be`) was retained and the retry (`job-594b424d2f`, `w2-reconciled`) was canceled while still queued with zero attempts. No duplicate case output entered reduction. These are submission events, not data or algorithm changes.

| World index | Job reference | Working shard |
|---|---|---|
| 0 | `job-be680ffce6` | `w0` |
| 1 | `job-05930cf36d` | `w1` |
| 2 | `job-c1a81e21be` | `w2` |
| 3 | `job-b7eac89946` | `w3` |
| 4 | `job-ab334d30ec` | `w4` |
| 5 | `job-5ca747eebf` | `w5` |

Verified exact production membership decoding on world 0 at both the first and last outer replicate and the integration-check boundary: pooled TV, quota, count-aware, offset-weighted union, and two-stage, spanning regular/deep face tests, reference probes, and eligible independent iid audits. See `simplex_experiment.replay` for commands and hash checking.

All six production runs completed: 12,288 independent world/replicate fit keys, 1,916,928 policy-case rows, 16,384 independent-mixture audit rows, no excluded or missing keys. Reducer `job-5db5a8dfa0` used one requested CPU and 10 GiB requested memory, with one BLAS/OpenMP thread; it verified the frozen case matrix and hashes and completed successfully. Actual process CPU time was 911.198 s for the main-world runs combined, 140.743 s for the oracle, 72.604 s for reduction, and 16.781 s for the pilot (1,141.326 s in these four stages in total). Stages and independently launched worlds can overlap; the CPU sum is not elapsed pipeline wall time. The largest single-process peak RSS was 2,833,964 KiB in reduction. Measured per-stage resources and delivered bytes are in `results/resources.json`; compute the same ledger with `python -m simplex_experiment.resources --out .run/replayed-resources.json` from the analysis directory. Smoke, selective decoding checks, queue, copying artifacts and writing/building the document are not included in the summed process CPU.

After internal review, job `job-34dd8a0214` reran only the reducer on the same checksum-verified original cases to address constant-sample interval degeneracy. It used one requested CPU and 10 GiB requested memory, with one BLAS/OpenMP thread, and measured 57.246 process CPU s, 57.342 worker wall s and 2,846,628 KiB peak individual RSS. The active-stage ledger in `results/resources.json` includes this revision instead of the original 72.604 s reducer; counting both reducers gives 1,198.572 process CPU s across the same included stages. `BOUNDARY_REVISION.md` and `results/boundary_audit.json` document the methodological and result changes; the production manifest and case archive are unchanged.

The shape and count calibration comparison was specified before production. The additional paired rank-mechanism ledger consumes existing replicate results (no refits or altered policies); its gaps are secondary, with the `rank_lattice − quota` direction and a within-row interval family. The oracle and attained analyses distinguish a common requirement from identical attained coverage, with separate coverage/slack calculations for empirical and pessimistically feasible candidates. No forbidden materials were searched or accessed in the analysis.

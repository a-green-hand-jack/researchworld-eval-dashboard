# CPU run record

Environment used: Python 3.11.2; exact package versions in `requirements.txt`; Linux x86-64/glibc 2.36, zlib 1.2.13. Single-thread bounds `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`. The research sandbox reports an Intel Xeon Gold 6230 at 2.10 GHz (`lscpu`); the individual reproduction worker's CPU model was not logged. No GPU, model training, inference, or private API was used.

## One complete analysis reproduction

A fresh paper-dev checkout (`bc104a96aacf70dd4910b0b01093503397562c2d`) passed Git LFS integrity checks and regenerated every analysis result byte-for-byte via `analysis/reproduce.sh`. The **allocated resources** for this clean `local-compute` worker were **one CPU and 2,400 MB of RAM**. That allocation sufficed; neither peak resident memory nor the minimum possible memory was measured.

| Sequential stage of that one run | Measured elapsed (s) |
|---|---:|
| Solver and independent public-board tests | 12.49 |
| Primary audits on both boards | 28.81 |
| All response, convention, design and roster sensitivities | 126.46 |
| Targeting controls | 8.10 |
| Diagnostic aggregation | 2.88 |
| **Total over the five timed stages** | **178.74** |

The total is the sum of the five consecutive Bash `time -p` measurements from that run (about 3 minutes), not a sum of stages from different workers. User plus system CPU time over the same stages was **176.63 s** (0.049 CPU-hours). Input files were already fetched; the script rechecked their hashes and parsed their metadata before those timings. Input preflight, network transfer, environment installation, checkout, output comparison, presentation rendering and PDF compilation are not in this analysis total. The later reversal-onset summaries also matched byte-for-byte when derived from the independently regenerated inverse records.

**Observed storage footprint** (file lengths, not peak temporary space): five hashed downloads total **8,415,004 bytes** (8.03 MiB); the 74 finalized result files total **13,441,491 bytes** (12.82 MiB), including compressed case data and tabular summaries. That is 20.84 MiB for the inputs plus one output tree, or 33.66 MiB when keeping both the published and regenerated output trees. These measurements exclude checkout metadata, Python packages, and paper/presentation files.

## Original execution and validation stages

These separate Bash `time -p` measurements record elapsed wall seconds (rounded) of original jobs and checks, including repeated stages; they are not one sequential reproduction. Resource placement and host load vary. Every completed primary and diagnostic run kept its stated roster and task/cap grid. All published optimal supports and all-task impossibility checks replayed; no primary or diagnostic case was left solver-unresolved.

| Observed step | Elapsed (s) | Detail |
|---|---:|---|
| Independent validations | 12 | Literal seeded powersets, forced joint MILP fallback fixture, exact inverse tests, and public six-task all-cardinal/matched-Borda subset check |
| Primary HELM / Open LLM | 3 / 27 | All entrants, all nine caps, matched inverse frontiers |
| HELM sensitivities | 11 | Response, convention, design and roster groups |
| Open LLM initial responses / design / roster groups | 29 / 5 / 6 | Full Raw response audit, fixed-cohort controls and perturbations; later design added exact inverse audits of deduplicated rosters |
| Open LLM conventions | 106 | All-target weak-first and two alternate precisions, matched inverse frontiers and upper-median control |
| Targeting on both boards | 8 | Main additive and headroom cases, closed-form/enumeration or 8,192 draw MC |
| Final combined sensitivities / diagnostic aggregation | 125 / 3 | All finalized response, convention, design (including identity-specific inverses) and roster outputs, plus conditional range and bounds summaries |

A typical repeat of the full single-thread script should take several minutes plus five small source downloads. The study stayed well below the four CPU-hour planning bound.

## Failed setup/check attempts and departures

- The base scientific environment lacked PyYAML; the parser dependency was installed and pinned. One probe using `/usr/bin/time` failed because that binary was not present; elapsed times use Bash's `time` keyword.
- The first HELM card parse stopped on the pinned `auxiliary_train` config, which has no test split. It was corrected to read only actual named subject test splits (excluding `all`); the finalized parser verifies the 57-column alignment and reproduces every observed correct count. The failed parse produced no HELM outcome data.
- A hand-written even-median fixture initially expected three edits on a row for which one sufficed. The fixture was corrected to specify eight low cells and four high cells over 12 tasks (so three edits are necessary), not by changing the solver. Seeded exhaustive and independent public checks passed after correction. A separate two-binding-rival case forces the MILP fallback; no published result required that fallback.
- One short launcher command timed out waiting for the tracking response, but its targeting job started and exited successfully and was not treated as a failed computation. No empirical analysis was abandoned for budget. The optional Open LLM per-model `results` archive and MMLU item data were unnecessary for the stated frozen score-table audit and were not downloaded.
- No known exposure to the withheld study or pages citing/reproducing it.

# Run record

Environment: Linux x86-64, Intel Xeon Gold 6230 CPU @ 2.10 GHz, Python 3.11.2, one process and one BLAS thread per analysis. All empirical studies used CPU. Peak memory means Linux process maximum RSS, not an allocation or aggregate project peak.

| Stage | Status | Recorded elapsed | Notes |
|---|---|---:|---|
| Acquisition/schema exploration | Completed | Not metered as a stage | Four successful checksum matches; public NBA slice had two neutral-site games; all overlapping MT cells matched exact conversation records. |
| Initial smoke | Failed | Not captured | Arena refit hit the iteration cap with Armijo testing near a flat objective in floating point. Added a full local Newton step for small predictor displacements before checking again; retained final residual checks. No observations were dropped. |
| Corrected primary smoke | Completed | 40.049 s | Same design and deterministic settings, 5 random draws per snapshot/budget, 5 bootstraps, 3 human rerolls; no smoke results in paper. |
| First full primary | Completed; superseded export | 106.385 s | Same scientific settings as release. Final export additionally records explicit realized budget shares and zero self-exclusions. |
| Follow-up box smoke & first full | Completed | 5.951 s and 6.586 s | Used corresponding primary exports; follow-up added after smoke, kept separate from primary. |
| Tiny exhaustive model tests | Passed | 0.096 s in early test | Synthetic cases are unit checks only. |
| Exhibit/proof development | Completed | Not consistently metered | Fixed a syntax typo in the reducer, booktabs alignment across `\input`, missing `xcolor`, and an inherited bare URL PDF link. Verified the corrected proof. |
| Final primary | Completed | 102.829 s | 40,000 random refits (4 panels × 5 budgets × 2,000; MT draws paired), 2,000 paired bootstrap draws, 128 alternate human panels and co-indexed GPT-4 pools, the deterministic primary and alternate audits. 402,124 KiB max RSS. |
| Final box | Completed | 6.308 s | Four primary fits and the original audit results; no extra random replicates. 533,832 KiB max RSS. |

Final recorded study subtotal: 109.137 s sequential elapsed, about 110.36 CPU seconds (user + system). Individual per-fit/per-batch time is in `results/resources.json` and `results/box_resources.json`; this subtotal excludes package verification, rendering, compilation, setup, development and network transfers. Acquisition and development were not fully measured, so no total project CPU cost is asserted. Unused optional datasets were not analyzed. The experiment does not estimate the effect of insertions/deletions, rater-level corruption, or live policies; there are no unfinished runs reported as completed.

## Independent replay and endpoint checks

A clean extracted bundle in a new venv downloaded all four raw files again, passed the checksum check and unit tests, ran a fresh primary study (102.942 s) and box follow-up (7.244 s), and matched every stable keyed export within tolerance. Generated LaTeX fragments and the standalone figure matched byte-for-byte. Both the distributed and freshly rebuilt proof passed six-content-page, embedded-font and link-action checks. Build stages and dependency installation are not part of the empirical runtime subtotal.

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python src/check_endpoints.py` is an additional numerical check (not needed for the table generator). It reconstructs the shortest recorded witnesses and checks criterion slack at all primary endpoint bounds. It also enumerates the 2,316 distinct one-edit score shifts for Arena, confirming from nonlinear refits that none takes away the leader's strict lead. It prints no row identifiers.

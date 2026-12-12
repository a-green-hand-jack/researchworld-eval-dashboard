# Independent review of the fixed-budget SHAP study

The review supports the prespecified, fixed-game one-shot audit on both datasets. Neither the focal same-budget comparison nor the two-pair examples establish superiority of the contrast gate over split-half agreement. [Review 08](reviews/08-supported-contribution.md) gives the low-cap check: at both illustrative settings split-half cleared the pointwise criterion with higher coverage, and the stricter contrast policies only pruned its displays. Outline v1.3 (`80b54b3882ba909a744a10e0835b395ecbaff40a`, wiki `a3938b95f890882038e0aca5eaff4bad8785e266`) and the revised positioning (`494d944d118d74772a0bffaa1f2cee99fa62e7f4`) carry this distinction correctly. No additional design change is requested.

## Audit trail

- [01–02: estimand and revised Brief](reviews/01-brief.md), [revision](reviews/02-brief-revision.md).
- [03: pre-test Outline and precision](reviews/03-locked-outline.md), [04: fixed-cap comparator fidelity](reviews/04-selective-display-revision.md), [05: sparse paired interval](reviews/05-pretest-interval-lock.md).
- [06: development lock and resolved oracle precision edge](reviews/06-development-lock.md).
- [07: held-out headline and display trade-off](reviews/07-result-driven-outline.md), [08: two-pair selective utility](reviews/08-supported-contribution.md), [09: completed supplemental evidence](reviews/09-within-fit-and-diagnostics.md).

Reproduce the independent checks with `python check_design.py` (planning arithmetic and synthetic fixtures); `PYTHONPATH=/path/to/analysis python check_locked_code.py --expect-fixed` (synthetic code checks after the coerce-to-float32 fix); and `python check_results_story.py /path/to/analysis/results --supplement` (frozen case exports, with `lock/calibration.json` next to `results/`). These are review checks only; the production analysis and manuscript belong to their respective owners.
# Release verification receipt

Agent sign-off for the specific compiled candidate recorded in `gates/candidate.json` (SHA-256). Public research artifact, not accepted/published conference work. The supplied PDF, source and raw trial ledgers use one numerical revision. No external peer review was claimed.

## Experiment decisions

- Finite-graph node-weighted all-treated minus all-control target, one observation snapshot, identical within-design data rights; graph/partition fixed. Main seed root 983729; clean development pilot root 24511; conditioning is at graph, not at node or method row. Pilot sources and final code hash are in the receipts. No DGP-informed model selection; outcome-free percentile knots and a fixed, prespecified method roster.
- Table 1 decision at 0.10 MAE units with Bonferroni intervals: dense individual cubic shows material harm; clustered cubic fails the predicted improvement and its observed loss is below that margin; Stanford3 threshold clustering fails the predicted practical improvement (direction unresolved); two-hop feature improvement clears the margin. All matched rows and unfavorable cells preserved. Noise-SD sensitivity and degree-tail composition descriptive only.
- The pilot-based 0.07 half-width target remains unmet for dense individual Cubic vs Linear; the realized half-width is about 0.318, adequate to establish material harm but not to estimate it to 0.07. The bundled feasibility checker flags precisely this cell (planned 1,024 vs approximate 13,894). Other primary cells passed the width target. No missing primary trial or fit failure. Stage outcomes: initial Stanford numerical overflow before masking (archived warning log), clean pilot rerun and main complete, first LaTeX pass failed on missing `xcolor` (fixed before release); initial proof checker needed explicit uncertainty wording and a prose cross-reference, and a review adapter needed CSV column reordering (all fixed and rechecked).
- Protected same-snapshot alternatives include Cubic, Spline, TwoHop, Hájek-80/100 and HT-100; one-hop weights not identified for arbitrary two-hop DGP. Staggered multi-wave/optimized designs and graph feature selection remain untested under their native contracts. Full-exposure HT summaries do not verify tail accuracy; equation and exact lower bound document why.

## Commands and outcomes

| Command / check | Outcome |
|---|---|
| `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python simulate.py --phase pilot --out results/pilot` | Clean rerun exit 0; all dev keys and finite numeric results validated after mask fix |
| `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python simulate.py --phase main --out results/main` | Exit 0; seven completed CSVs and source/data/plan-pinned receipts |
| `.venv/bin/python test_simulation.py` | Exit 0; exact small-graph propensities and HT, OLS contrast/covariance, aliasing/fallback |
| `bash reproduce.sh analysis` | Exit 0; fresh table, figure and summary generation, clean PDF build and independent recomputation |
| `.venv/bin/python verify_release.py --replay audit/scratch/trials` | Exit 0; 672 cells/688,128 rows verified, independent intervals and exhibit-value checks; seven byte-exact scientific CSVs after the full scratch simulation |
| Scratch `exact.py --out ...` and `cmp` of three output files | Exit 0; exact bounds, exposure composition and TeX values reproduced separately |
| `bash run_skill_checks.sh` | Per-check statuses in `skill-checks.log`; decision/plans/comparators/points/placed proof/layout/manifest and claims all pass except the one sizing finding explained above |
| `.venv/bin/python audit/support_rates.py results/main audit/scratch/trials` then `check_rate_ledger.py` with `gates/support-plan.json` `gates/support-rates.csv --replay gates/support-replay.csv` | Exit 0; 28,672 keyed support-rate records, 1,024 independent trial IDs per graph/design/metric |
| `latexmk -pdf -g -interaction=nonstopmode -halt-on-error main.tex` (under `paper`, with documented `SOURCE_DATE_EPOCH`) | Exit 0; pages 1–8 body, 9 references, 10–11 appendix, 12–18 completed checklist; all core exhibits within cap. No unresolved labels or overfull boxes in final log. Final exhibit pages rendered and visually inspected in their PDF context. |
| staged `PYTHON=/work/.venv/bin/python bash .../reproduce.sh analysis` from `/`, local archived raw rows only | See `recipient-rebuild.log` and `DISTRIBUTION.md`; staging has no graph or auxiliary result source outside the released inputs |

## Checks with no matching inputs

- `plan_paired_binary.py`: primary endpoints are paired *continuous* absolute-error differences, not binary wins; use paired SD/interval sizing and independently reconstructed Student t intervals, not a distorted binary planning model.
- `check_split_reads.py`: there is no adaptive between-record training/validation/outcome read stage; each estimator consumes its own experimental snapshot. The split is disjoint simulation trial roots, checked in plan/code and paired ledger and documented in the method manifest. No claim of a graph-level holdout or audit based on fabricated access traces.
- `check_flow.py`: no diagram with canonical edges is used; Figure 1 is a measured MAE plot. Figure 2 is an error-component display. Pipeline stages, shared assignments and privileged truth are given in Methods; both figures undergo numeric-panel and placed-proof checks.
- `audit_decisions.py`: no one-sided per-experiment declaration, coverage, or selective-prediction ledger exists. Table 1 gives four aggregate paired mean differences. The independent recomputation checks denominators and interval endpoints. No formal claim of per-run decision calibration or equivalence.

Graph count does not support graph-population uncertainty. Heavy-tail inference for HT and real-platform deployment accuracy remain scientific limitations, not release-integrity failures. Literature provenance is bounded by the authorized source set; no study-priority claim.

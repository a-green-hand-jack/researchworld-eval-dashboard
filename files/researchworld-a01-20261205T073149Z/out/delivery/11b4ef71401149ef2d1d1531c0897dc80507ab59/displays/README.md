# Display pipeline

Presentation owns encoding, formatting, and rendered audit; the solver, budget-pass decisions, roster, and uncertainty estimates come from the analysis owner. `encoding.py` never recomputes a score, lead, cap, or budget tolerance. Only after the input adapter verifies unique keys, scope, and completeness are rows paired for display. Never fill an absent or ambiguous case with “neither.”

## Include contract (NeurIPS, 5.5-in full text width)

Paths below are relative to the integrated paper source root. LaTeX wrappers, captions, cross-reference labels, and results prose are report-owned. Native tabular fragments use `booktabs` and local 9 pt `\small`; no resize box.

| Artifact (`displays/generated/…`) | Main-text evidence and reading directions |
|---|---|
| `scorecards.tex` | Pinned HELM MMLU and HF Open LLM inputs: task unit, score processing and reconciliation to the actual board, eligible roster, leaders and fixed paired denominators, including reference-mean near leaders. Use native LaTeX. |
| `actual_rivals.pdf` | Four-way paired counts / fixed census N, shown as shares for every integer k, every locked average total point budget and no total cap. Panels are outcome categories, rows are boards. Also show the c=10 pp and B/d=1 pp per task anchor (dashed outline) and label the ∞ row as no total cap in caption. Caption defines c=10 pp and the share denominator once. A nonzero-only nonlinear colour scale separates absent from very rare outcomes; exact counts are retained in source/readout. |
| `effort.tex` | At locked actual-rival `c=10 pp, k=ceil(d/4)`, three columns of median [Q1, Q3] for mean cost, median cost, and their **within-target** signed difference in total pp, all on the same finite pairs (`N finite / N census`). Not conditioned on passing at a finite `B`. `frontier_examples.json` will record the rule-checked inputs for the prespecified example(s) at this slice and 1 pp/task average total budget, distinct from the absolute-effort summary. |
| `matched_deficits.pdf` | Three reachable outcomes at the locked cap and total budget, actual rivals and both common deficits, ordered by the prespecified k values. Every bar uses the full paired challenger denominator; `neither` is the complement to 100%, with all four integer counts in `anchor_counts.tex`. Board rows have different zero-based y-scales so HF's rare promotions remain visible. Bar heights are marginal, not same-target persistence. Above-ceiling transplants would be retained as failures; none occur here. |
| `gap_persistence.tex` | Exact paired persistence, with each numerator counting actual rule-exclusive targets with that same exclusive outcome under **both** transplants, and each denominator counting actual exclusives for the indicated rule. A zero denominator is not a zero rate. Full cross-condition transition cubes and common-valid-only results supplement this readout. |
| `targeting.tex` | Matched oracle/support-uniform results for each rule, equal breadth/cap/total budget, with near and census Ns separated. Marginals in percent, paired uniform difference in pp (median minus mean). When sampling is used, reported marginal MCSE also applies to oracle–uniform because oracle is fixed; the last column has a separate paired MCSE. Superscript E in a mixed table indicates exact support computations. Monte Carlo precision applies to support draws only; there is no sampling of submissions. |

`cap_grid.tex` gives the crossed cap/breadth readout at 1 pp per task for both census and near strata. `cap_brackets.tex` counts which tested absolute cap first reaches each full-breadth target at 1 pp per task or no total cap (100 pp equivalent to headroom-only; `None` means never on the tested cap grid). An endpoint labels an interval between this cap and the prior tested value, not an exact critical cap; `cap_brackets_by_k.json` includes the other prespecified breadths. `minimum_breadth.tex` shows the range of minimum k among reachable targets and the unreachable count at the locked cap and spend; exact per-target minima with all seven spend levels are in analysis. `anchor_counts.tex` shows all four counts including the `neither` complement, on census and near strata. In both boards, the common-valid cohorts are identical to their original cohorts, checked against the above-ceiling flags and archived transition counts. Count tuples in both appendix tables are **both / mean only / median only / neither**. A dash in `gap_persistence.tex` denotes no actual-exclusive targets (zero denominator). Never compare costs among two distinct survivor sets or subtract infinities. The analysis files retain the full per-case results, control grid, bracket checks and transition cubes.

## Reproduce and trace these files

From the integrated root with `analysis/` hydrated (`git lfs pull`):

```sh
python3 -m pip install -r displays/requirements.txt
python3 -m displays.generate
python3 -m displays.sensitivities
```

The primary driver consumes `analysis/results/census` and `analysis/results/targeting` by default; use `--census`, `--targeting`, and `--out` to change these. For the sensitivity driver use `--results` and `--out` (defaults `analysis/results` and `displays/generated`). This is CPU-only rendering and crosschecking, not rerunning the solvers. Local runs on the archived outputs took about 8 s and 36 s wall time for the primary and sensitivity drivers, respectively. The primary census arrived from `experiment-repo` revision `b892fc94a2232c5a1b11d8e8fa0b189852c5e7f4`, integrated at `paper-repo:dev` commit `29ddd58574c6a63aca6db179e9c8da3a6b3e505d`; alternate designs and score resolutions came from `3e100d030a1b` integrated at `f4c6cc7d624208a2740fc47c3edf4e4d43bccc47`. The drivers record hashes of their inputs in `generated/source_hashes.json` and `generated/secondary_source_hashes.json`.

| Outputs | Driver / source-of-evidence |
|---|---|
| Scorecards | `scorecard_table`, `_verify_cohort`: `primary_sources.json`, `cohort.json`, `roster.parquet`, `targets.parquet`; counts and reconciliation compared directly against roster and target records. |
| Actual-rival sheet, cap readout | `_case_arrays`, `_check_grids_and_transitions`, `_extras`: same-ID `cases.parquet`, `[cap=.10,comparison=median]` pass flags from the exact predicate in `analysis/census.py:passes`, checked against `paired_grid.csv`; other full-cap slices in the separately verified grid. Zero outcomes are gray (not the lowest positive share). The ∞ strip drops the total cap only, retaining the 10 pp per-task cap. `primary_grid_readout.json` counts median-favoring, mean-favoring and tied **cells** (not targets) on this positive-breadth grid for each cohort and records exact full-breadth controls at each stated cap and total budget. |
| Matched deficits, persistence, exact anchor counts | `_check_grids_and_transitions`, `_extras`: align all three modes by immutable target ID and k, compare the stacked figures' marginal counts to `paired_grid.csv` and the transition/persistence cubes to `transitions.csv`. |
| Effort, deterministic examples | `effort_quantiles_pp`, `illustration_index`, `_case_illustration`: costs at actual/c=.10/k=ceil(d/4), same targets with both finite, NumPy linear quantiles; first available outcome group both, exclusive of either, then neither, followed by mean competition rank and lexical archive ID. Deficits from `targets.parquet`; edited task counts from `witnesses_3.npz` with the checked positive-edit tolerance. |
| Minimum breadth | `_check_minimum_breadth`, `_extras`: first passing k in the case flags, compared entry-by-entry against `min_breadth.parquet`. |
| Targeting | `_targeting`: each cell in the compact table checked against per-target `*_supports.parquet` and exact oracle flags from the cases. Conditional MCSEs are verified using the shared-support outcomes under both rules. Unrounded means and the source's conservative pointwise conditional Hoeffding half-widths are preserved separately in `targeting_readout.json`. |

| Sensitivity output (`generated/…`) | Scope, semantics, and trace |
|---|---|
| `design_sensitivity.tex` | Actual rival thresholds for each design, full breadth, one average pp total budget. Absolute cap 10 pp unless a fraction of task headroom is named. Rows distinguish original paired targets from eligibility refreshed for the tested score/rival policy. Outcome order is both / mean only / median only / neither. Finite-pair N and median paired Δ (median rule minus mean rule, summed pp) ignore the finite budget. `_alternates` replays displayed `variant_grid.csv` counts and matched cost quantiles from `variant_cases.parquet`. |
| `slate_sensitivity.tex` | Every single-task omission, new d and recomputed rival thresholds, 10 pp cap, one average pp total budget on the new slate, four marked breadths. Ranges are taken over omissions, not sampling intervals. Net equals median-only minus mean-only **within each omission** before taking the range. New leaders were original challengers but lead or co-lead under a refreshed rule; new challengers were not original paired targets. `_alternates` cross-checks all rows in these ranges against cases and `variant_cohort.csv`; `hf_omission_readouts.json` retains the six named HF omissions at smallest and full breadth for prose. |
| `hf_task_units.tex` | One original audit-verified common roster for both task units (459 entries), separate original and refreshed paired Ns. BBH children replace, not augment, the original BBH family score. Cap 10 pp; total budget averages one pp on each new slate, so summed B differs with d. Outcome order is both / mean only / median only / neither. `_hf_units` uses the verified join overview and checks `task_unit_grid.csv` against same-ID `task_unit_cases.parquet` and `task_unit_cohort.csv`. |
| `helm_item_resolution.tex` | Fixed complete HELM roster and matching baseline rivals and paired cohorts, 10 pp cap, breadths at one average pp plus full-breadth no-total-cap control. Continuous and integer-certified outcomes use order both / mean only / median only / neither; bracket-ambiguous rows outside the four certified counts are not classified until independently resolved. Last column counts all exactly reachable median targets using the odd-median lattice solver. `_item_resolution` matches the continuous comparator to the primary paired grid and checks statuses and exact median flags from `item_cases.parquet` against `item_grid.csv`. |

## QA

The production driver validates exact case joins, integers, denominators and pass flags independently against verified analysis artifacts. The fixture-only checks below test reducers and standalone vector output, not the research findings. Run from the repo root:

```sh
python3 -m unittest -v displays.test_rendering
```

At 5.5 in and 9 PDF pt, the asset heights are 3.42 in (full-k reachability) and 2.76 in (marginal matched deficits). Both standalone assets were checked by extraction and reading-scale inspection; `pdffonts` found embedded TrueType fonts and no Type 3. They satisfy the venue owner's published recommendation (~8 printed pt for figure typography; the official template specifies legibility rather than a separate figure size bound). No test fixture may be embedded in the paper. Recheck the authoritative display inputs against the actual panel values and headlines. After fetching the system PDF and its `built-from` commit from `paper-repo:document`, match vector labels to the corresponding assets and check placed width and effective type size:

```sh
python3 -m displays.audit_pdf /path/to/system/document.pdf \
    displays/generated/actual_rivals.pdf displays/generated/matched_deficits.pdf
```

Inspect the same pages at print size, including native table typography, adjacent pages, captions, and float references. Do not build a separate manuscript. See [`AUDIT.md`](AUDIT.md) for the observed interim placement and checks.

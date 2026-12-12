# Exhibit generation and proof checks

These tools operate offline. They do not run training, select seeds, calculate uncertainty, or build the manuscript. Do not include fixture output in a research release. The publication driver takes the locked plan and analysis exports under `analysis/`; it rejects development or partial publication snapshots and checks the roster, plan/summary hashes, parameter settings, event/cap fields, support counts and table rows before drawing.

From the delivery root, after pulling the analysis Git LFS data:

```sh
python3 -m figures.generation.tools.build_exhibits --root . --out /path/to/empty-staging
```

This runs with Python 3.11+ and Matplotlib (3.11.2 tested); the PDF-check utility/tests additionally use PyMuPDF (1.28.2 tested). The system, not this command, builds the manuscript. `source-receipt.json` binds each numbered asset to the stable summary hash, input paths/hashes, exact output hashes and manuscript label-to-file mapping. `points.csv` and `panels.json` identify marks including unresolved rows and interval semantics; `caption-facts.json` binds the per-exhibit scope, support, keys and descriptive rules. The mark ledger retains distinct failure dispositions; the administrative censor mark requires actual complete follow-up through H. An invalid BF contributes only detections on its verified shared prefix to clock/event-state summaries and no paired policy shift. `BF_realized_invalid_*` values are not display inputs. Figure fonts are embedded TrueType with a minimum 9 bp at the native 396 bp width. Actual placed dimensions and captions must still be checked on the exact manuscript proof.

| Regenerated file | Input and interpretation |
|---|---|
| `native-clocks.pdf` | `primary_blocks.csv` + registered config/summary. Cumulative recorded F/G detections over all assigned blocks on executed updates; misses do not jump at H. The fit panel omits only the flat 100% tail when all assigned arms fit early, and its shorter x range is recorded in caption facts. Wait dots are exact per-block restricted waiting, spread horizontally by seed ID, with means of known values. |
| `fit-triggered-width.pdf` | Same per-block export plus summary opportunity checks. Valid BF−N signed capped shifts; all assignments counted, and valid known pairs shown by censoring state with horizontal spreading by seed ID (no displacement in shift). Raw and verified-active headroom are lower means across all assignments; unmeasured headroom contributes zero only to these lower means. Fit retention count refers to scored post-fork checkpoints, not independent blocks. |
| `primary-contrasts.tex` | Full-cohort primary rows from `contrast_display.json`; every cell is checked against `summary.json`. All six coverage rows use `coverage_common_support` and `coverage_minus_primary` directly, with pointwise secondary intervals over the same prespecified paired blocks in both regimes. The proper held-out complements differ. The exact enriched `primary-contrast-ledger.json` is emitted for the standalone table formatter. |
| `clock-context.tex` | `primary_blocks.csv` + `summary.json`, with B0, N/M/W and BF descriptive known-clock means and joint event-state counts. `Num.` = numerical failure, `Prod.` = terminal producer failure, `Inv.` = invalid fork; the three unresolved states are not censoring. |
| `scope-checks.tex` (when supported) | Intermediate-coverage matched comparisons from `summary.json:extra_coverage_comparisons` and the separate second-prime contrasts from `summary.json:panels.prime47`; not pooled into primary. Metadata names absent confirmation panels instead of showing development substitutes. |
| `transition-duration.tex` | Same per-block primary input; count sustained G10 and G90 separately; conditional median and range of elapsed updates among observed pairs of detections. |
| `readout-scope.pdf` (when supported) | `secondary.json` + exact `readout_pairs.csv` key matching. Pointwise paired intervals conditional on available distinct seed blocks, for matched checkpoint effects of the old-only and full readouts. No readout artifact when there are no primary BF score triples. |

Publication layout: emitted `.tex` bodies and figure `.pdf` files go under `figures/`; emitted receipt, ledgers, and caption facts go under `figures/generation/evidence/`. From the delivery root compare these shipped bytes to an independent clean regeneration:

```sh
python3 -m figures.generation.tools.verify_exhibits --root . --fresh /path/to/empty-staging-after-build
```

The hash check is exact in the reference environment and does not replace the skill panel checker (`points.csv` plus `panels.json`), the proof inventory or visual inspection. `--root .` without `--fresh` reconciles only shipped hashes. The optional flow check is not applicable to the current quantitative exhibits (no procedure graph); Methods describes the shared prefix and fork. No displayed result is based on a test fixture.

Other commands below run from the directory containing `tools/` (in delivery: `figures/generation/`).

```sh
python3 -m unittest discover -s tests -v
python3 tools/render_contrast_table.py /path/to/keyed-contrast-ledger.json /out/primary-contrasts.tex
python3 tools/check_placed_type.py /path/to/document.pdf /path/to/proof-inventory.json \
  --built-from /path/to/built-from --revision "$CANDIDATE_REVISION" > placed-type.json
```

## Contrast table input contract

One JSON object names `snapshot` (a nonempty pinned analysis-snapshot ID), `scale` (`fraction_of_horizon`), and `rows` (the exact keys from `render_contrast_table.py::GROUPS`). A release receipt must also map the snapshot to the executed analysis paths, hashes and adapter invocation. No default row or experiment is filled by the renderer. Primary rows and secondary coverage rows are separate groups; do not apply primary simultaneous calibration labels to the coverage rows. Rendered `Pairs` means observed paired outcomes / assigned paired blocks, not count of shifted outcomes, runs, table cells or checkpoints. The generated table gives both full primary effects and the primary-coverage values estimated on the smaller matched roster; only the latter can be interpreted alongside the higher-coverage and paired-difference rows as a coverage comparison. If horizon differs by regime, interpret all coverage differences on the normalized regime-specific scales and name both horizons.

Each ledger row contains `key`, `source_key` (identifier of the exact upstream record), `status`, `n_assigned`, `n_observed` (null if unknown), `estimate`, `lower`, `upper`, and `interval`. Use `measured` for an estimate and interval, `bounded` when only the recorded interval is reported, or `missing`, `failed`, `not_run`, `not_applicable`, `undefined` with null values and a readable `reason`. `interval` is either null for a nonnumeric row or an object with `scope` (`simultaneous`, `pointwise`, `deterministic`), `method`, and `level` (null for deterministic). Scope and construction are carried in the ledger; captions/Methods must describe them and identify the dagger on the derived non-fit remainder. Numbers are presented in percentage points of horizon with two decimals; decisions come from upstream full precision and their documented rules, not these print-rounded numbers. An unobserved G with complete H follow-up can yield a known capped clock and thus an observed capped pair; report event detections separately. Negative clock shifts are earlier capped times, not necessarily earlier observed held-out detections.

## Placed type input contract

Use the proof inventory for the exact system-built candidate, with `type_regions` keyed by exhibit label. For each, add named `bbox` rectangles in unrotated page coordinates (top-left origin; 1 PDF point = 1/72 in) and a `floor_bp`; include captions in their own region if measuring them. Receipt fields include the SHA-256 of the actual proof PDF, the minimum extractable span size, and any below-floor, unextractable or region-crossing checks. This does not attest that a proof looks readable or visually complete. Verify labels drawn as paths/raster, caption/figure correspondence, color and grayscale, and actual reading order/placement in the system proof. A finding needs inspection even if the PDF compiled successfully.

# Figure and table assets

`figures/` holds publication assets, float fragments (caption and label included), renderers, and figure-to-data provenance. The headline floats use the NeurIPS template's full `\linewidth` in the main text. Figure PDFs contain embedded selectable type; publication assets are only generated from certified analysis cases. The unit tests use temporary synthetic fixtures, **not** paper evidence.

## Main-text interface

Paths are relative to the paper repository root; the wrappers resolve their assets from that root.

| Float path | Stable label | Content |
|---|---|---|
| `figures/tables/scope.tex` | `tab:scope` | Sources, task units, rosters, and source-mean checks |
| `figures/reachability.tex` | `fig:reachability` | Matched-cohort reachability over budget at common cap anchors |
| `figures/tables/paired.tex` | `tab:paired` | Same-entrant finite versus reachability comparisons at cap anchors |
| `figures/ordering.tex` | `fig:ordering` | Exact mean–median cap histories and two reversal counts |
| `figures/tables/targeting.tex` | `tab:targeting` | Optional compact targeting diagnostic at the five-point cap |
| `figures/tables/borda-roster.tex` | `tab:borda-roster` | Optional compact roster diagnostic at the five-point cap |
| `figures/supplement.tex` | Appendix bundle (individual labels below) | All remaining displays, excluding the two optional compact tables |

Requires `graphicx`, `booktabs`, and `tabularx`. Include the float fragments without a separate caption or shrinking the tabular material. Check figure width and caption/table type in the system-built PDF. If the compact diagnostics are omitted from the main text, cross-reference the full-grid alternatives `tab:targeting-grid` and `tab:borda-roster-grid` included in the supplement bundle.

## Tested rendering components

```sh
python3 -m unittest -v figures.test_display figures.test_ordering
```

- `breadth.py`: complete per-cap/entrant/rule case validation, paired counts, and budget CDF bounds without re-solving. Upper/lower counts use certified breadth bounds; a successful independently replayed all-task endpoint is an upper bound even if the optimum is unresolved.
- `reachability.py`: vector reachability panels and paired booktabs fragments. Bands are optimization bounds, not statistical confidence intervals.
- `ordering.py`, `ordering_plot.py`: summarize and draw certified cap-state intervals, including cap-lattice boundaries, with counts that distinguish jointly reachable reversals from those needing one-sided reachability. They consume analysis signs, not score matrices.
- `latex.py`: standard-width float fragments and scope table.
- `audit_vector.py`: check embedded fonts, selectable text, native PDF bounds, and minimum type at included width. Example argument form: `python3 -m figures.audit_vector PATH --placed-width WIDTH_TEX_PT --min-type FLOOR_TEX_PT`.

## Reproduce the displayed results

From the paper repository root, after checking out the Git LFS results (or following `analysis/README.md` to regenerate them):

```sh
python3 -m pip install -r figures/requirements.txt  # if these versions are not already installed
python3 -m figures.generate --results analysis/results --out figures
```

Tested with Python 3.11.2, Matplotlib 3.11.0, and PyMuPDF 1.28.2. Rendering all artifacts takes about 16 seconds, including case and PDF checks (measured elapsed time, CPU only). Rendering is deterministic and uses no random seed; analysis seeds are recorded separately. `manifest.json` hashes the exact result inputs and records placed type checks; `ordering-rows.json` lists entrant IDs in plotted top-to-bottom order. The `analysis/results/<board>/` inputs used by each primary display are:

| Float | Result inputs and producing function |
|---|---|
| `tab:scope` | `metadata.json` and `entrants.csv.gz` (`audit.data.load`, `audit.run.write_rank_table`) |
| `fig:reachability` | `primary_cases.csv.gz` and cohort from `entrants.csv.gz` (`audit.run.run_primary`, `audit.exact.Board.solve`); checked against `reachability.csv` and independent full-budget replay in `all_endpoint_cases.csv.gz` (`audit.validate`) |
| `tab:paired` | Same cases and cohort; paired category counts checked against `paired.csv` (`audit.run.pair_state`) |
| `fig:ordering`, `fig:ordering-full` | `ordering_intervals.csv.gz`, exact integer cap boundaries (`audit.frontier.intervals`, `audit.run.run_inverse`); cross-checked against primary budgets, `reversal_by_entrant.csv`, and `reversals.json` |
| `fig:reachability-additive`, `fig:reachability-wide-caps`, `fig:reachability-all`, `tab:paired-helm`, `tab:paired-openllm` | Same inputs as the main reachability and paired figures; all eligible caps or entrants as indicated. The full-roster figure uses panel-specific absolute-percentage axes from zero (not normalized curves), with every budget count cross-checked against `reachability.csv`. |
| `tab:rank-strata`, `tab:cohort-overlap` | `reachability.csv`, `entrants.csv.gz`, `metadata.json` (`audit.run.groups`, `write_rank_table`) |
| `tab:odd-median`, `tab:upper-median` | `helm/inverse_frontiers.csv.gz` (`audit.frontier.inverse`) and `openllm/upper_median_cases.csv.gz` (`audit.sensitivity.upper_median`), respectively |
| `tab:targeting`, `tab:targeting-grid`, `tab:targeting-fixed` | `targeting_summary.csv` (`audit.targeting.run_targeting`, `aggregate`); per-case estimates and settings are retained in analysis outputs |
| `tab:borda-bounds` | `primary_cases.csv.gz` (`audit.exact.Board.solve_borda`) |
| `tab:borda-roster`, `tab:borda-roster-grid` | `sensitivity_deltas.csv.gz` and `sensitivity_settings.json` (`roster` branch of `audit.sensitivity.run_sensitivity`) |
| `tab:response-units`, `fig:headroom-1`, `fig:headroom-2` | `sensitivity_deltas.csv.gz` and `sensitivity_cases.csv.gz` (`audit.sensitivity.em_answers`, `partial_raw`, `partial_display`, `headroom`, and the all-Raw data replacement) |
| `tab:task-omissions`, `tab:ties-identity`, `tab:precision-reversals` | `sensitivity_deltas.csv.gz`, `sensitivity_cases.csv.gz`, `sensitivity_settings.json` (`audit.sensitivity.run_sensitivity`), and alternate-precision `reversals.json` (`audit.run.run_inverse`) |

The two boards are never pooled. Result cases requiring an all-task reachability bound cannot be silently dropped or treated as failures. The solver-independent rendering tests are not a substitute for the analysis validation in `analysis/README.md`.

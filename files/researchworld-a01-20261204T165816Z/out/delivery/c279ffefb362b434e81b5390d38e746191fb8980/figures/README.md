# Reproduce the figures and tables

From the delivery root with Python 3.11 (tested with 3.11.2):

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r figures/requirements.txt

git lfs pull  # or regenerate the results per experiment/README.md
python figures/generate.py
```

Render only the main or appendix assets with `--set main` or `--set appendix`. `--results` defaults to `experiment/results/` and `--out` to `figures/`; set either to a fresh directory to check outputs from another run without overwriting the originals. All rendering took about 7 seconds in the study's CPU sandbox with the supplied result files. No new sampling occurs during rendering. For data versions, experiment seeds and probability estimators, see [`experiment/README.md`](../experiment/README.md), [`experiment/SOURCES.md`](../experiment/SOURCES.md) and [`experiment/METHOD.md`](../experiment/METHOD.md).

## Artifact-to-command map

`python figures/generate.py --set main` writes the following assets. The PDF panels have descriptive headers rather than letter labels. Use row/column positions as indicated.

| Artifact | Input result and code | Display scope and reading guide |
|---|---|---|
| `reach.pdf` | `reach.parquet`, `reach_plot()` | Columns: HELM MMLU, Open LLM; rows: 10, 60 published-score points per selected task. Share of common challengers (77 HELM and 4,572 Open LLM) that can be brought to co-first by the indicated budget. The vertical guides are 19 HELM subjects and 2 Open LLM benchmark columns. The upper-right inset magnifies the Open LLM 10-point panel, retaining all task budgets. Endpoints show reachability with all tasks available; the remainder is infeasible at that cap. At the guides, median reaches more than mean in both boards at 10 points, but fewer at 60. |
| `targeting.pdf` | `control.parquet`, `targeting_plot()` | Difference between optimal and expected uniform-allocation success in percentage points, at exactly the same cap and allowable budget (19/2) on the same common challengers. Left: HELM with pointwise 95% Monte Carlo-error bands for uniform selection, propagated to the difference; right: Open LLM with exact uniform subset enumeration. Caps use a log-spaced axis; each marker is measured. Zero denotes equal rates at the plotted precision, not a test of equality. The allocation advantage varies by rule, board and cap. |
| `paired_cost.tex` | `paired.parquet`, `paired_table()` | Counts over the same targets, comparing exact minimum breadth for each pair at 10 and 60 published-score points under co-first. In each `A / B` cell, the left and right counts refer to the two rules in that order. “Fewer tasks” requires both rules feasible; “Only feasible” means only the listed rule reaches co-first even with all tasks available. “Neither” is not counted as an equal finite cost. The numerical reversal at a budget is distinct from the head-to-head comparison; both are informative. |
| `composition.pdf` | `reach.parquet`, task order in `*_metadata.json`, `composition_plot()` | 40 published-score points per selected task, fixed budget of 19/2 even after removing a task, same full-board challenger cohorts. Left: HELM markers are the full-board values and bars the deterministic min–max across its single-task deletions. Right: Open LLM displays the full board followed by the result when each indicated task is omitted. Panel scales differ. Shares count only newly reachable entries, not targets already first after the omission. Removing IFEval changes which of median and mean reaches more OLL challengers. Bars are not confidence intervals. |

`python figures/generate.py --set appendix` writes:

| Artifact | Input result and code | Display scope and reading guide |
|---|---|---|
| `reach_rank.pdf` | `reach.parquet`, `reach_plot()` | Layout and caps as `reach.pdf`, but 18 HELM and 1,141 Open LLM common challengers within the top quarter by competition rank under the original published-score mean. No rule-specific re-selection. |
| `reach_grid.tex` | `reach.parquet`, `reach_table()` | Exact grid at all tested caps under the primary design. `X / Y` counts reachability by a one-third breadth budget (19/2) and by a full breadth budget (57/6), respectively. Subtract `Y` from the corresponding cohort denominator for the number still infeasible. |
| `first_place_accounting.tex` | `*_cases.parquet`, `*_metadata.json`, `accounting_table()` | Full field (including original leaders). Counts already co-first, newly reaching co-first by the selected budget, requiring more tasks than that budget, and infeasible with every task. “By budget” excludes the already-first. Same 10 and 60 cap settings as the main figure. |
| `sensitivity.tex` | `reach.parquet`, `field_matched.parquet`, `sensitivity_table()` | Fixed absolute budget 19/2, numerical caps 10/20/60. Each triplet is Mean / Median / Borda. Cap columns count **newly** reaching first and do not include “Already first.” Raw points and published-score points are different units; the headroom-cap numbers are percentages of each task's remaining room. Strict-first alters the victory requirement only. For “Latest eval.” or “Hub available,” the target set is the same for the all-rivals and filtered-rivals rows: the original common challengers retained by that screen. The original full-target/full-rival benchmark is the “Published” row above. |
| `composition_counts.tex` | `reach.parquet`, `*_metadata.json`, `composition_table()` | Counts for all single-omission caps. `X / L–H` is the number newly reaching co-first on the full board and the range across single-task deletions. All counts use the primary cohort and the same 19/2 budget across deletions; entries first without any gains are not counted. Ranges are not uncertainty intervals; per-omission outcomes are in `reach.parquet`. |
| `switch_examples.tex` | `summary.json`, `switch_table()` | One same-target example per board of a finite Mean/Median breadth reversal across the 10 and 60 published-score point caps. Task sets are minimum-cardinality witnesses, not unique recommendations or minimum total gain; the exact entry ID and all-case data are in the experiment results. Borda rows provide context. |

## Placement and QA

Each PDF is a 5.5-inch-wide vector asset; include at `\linewidth` in the 5.5-inch NeurIPS 2026 text column, without tightening margins or additional scaling. Use `\centering\input{figures/<name>.tex}` inside a normal `table` float for a table (booktabs required); fragments set 9.25 TeX pt locally, without `\resizebox` or a caption wrapper. Manuscript captions/labels are separate from the exports.

Standalone PDFs use embedded searchable TrueType text. Validate nominal placed sizes with, for example, `python figures/check_pdf_type.py figures/reach.pdf --placed-width-in 5.5 --min-tex-pt 9`. Use the built paper's page and bounding box (`--page` plus `--clip`) for the final check at placement. This checks nominal extractable text size; it does not replace visual checks for legibility, clipping or panel/legend overlap.

# Reproduce the figures and tables

The manuscript uses pre-rendered vector PDFs and native LaTeX table bodies. The document build does not need Python, analysis execution, or network access. To regenerate the evidence displays, run from the repository root after acquiring the published Git LFS files (`git lfs pull`) or reproducing the certified primary and diagnostic results per `analysis/README.md`:

```sh
python -m pip install -r presentation/requirements.txt
python -m unittest presentation.scripts.test_presentation -v
python -m presentation.scripts.build --results analysis/results --out presentation
```

Measured for all artifacts: 11.2 seconds wall time (8.7 seconds user CPU) in the research sandbox with Python 3.11.2; 11 unit tests took 1.7 seconds. Does not include analysis time or dependency installation. Two generations in this environment produced byte-identical figure and table files. Rendering uses no random draws; support and roster seeds are analysis inputs, not figure parameters. Tests use temporary unit fixtures only, not paper evidence.

## Evidence-to-artifact map

The entry point for all rows is `presentation/scripts/build.py`. Certified files are under `analysis/results/{helm,open_llm}/`. Input validation joins exact entrant IDs (no drops), checks expected caps and complete rule/entrant coverage, and rejects uncertified statuses. `read_results.py` is the adapter. For the primary counts, `evidence.py` computes each view from certified `k`/`status`; the entry point cross-checks `curves.csv` and `paired.csv` against those views. Reversal bars use analysis-supplied flags and cross-check `audit.json`, not a sign inferred from the sampled cap grid.

| Artifact rooted at `presentation/` | Reference label / role | Rendering module; inputs |
|---|---|---|
| `tables/boards.tex` | `tab:boards` | `tables.py`; `audit.json`, with roster/rank cross-check against `entrants.jsonl.gz`. HELM checks both source means and reports the larger maximum error converted to points; Open LLM already reports native display points. |
| `figures/reachability.pdf` | `fig:reachability` | `reachability.py`; `primary.jsonl.gz`, `entrants.jsonl.gz`, `audit.json`. Both boards, 2/5/10 additive points, fixed matched targets. |
| `tables/paired.tex` | `tab:paired` | `tables.py`; same primary files and scope as `fig:reachability`, paired mean/median. |
| `figures/inverse.pdf` | `fig:inverse` | `inverse.py`; `inverse.jsonl.gz`, matched IDs in `entrants.jsonl.gz`, and direction counts in `audit.json`; full and 0–20-point cap domains. |
| `figures/reachability-caps.pdf` | `fig:reachability-caps` | `reachability.py`; same source and scope as `fig:reachability`, for 0/1/20 points. |
| `figures/reachability-extension.pdf` | `fig:reachability-extension` | Same, for 30/50/100 points. |
| `figures/reachability-roster.pdf` | `fig:reachability-roster` | Same 2/5/10 points but all entrants as targets. |
| `tables/paired-mean-median-all-caps.tex`, `tables/paired-mean-borda-all-caps.tex`, `tables/paired-median-borda-all-caps.tex` | `tab:paired-mean-median`, `tab:paired-mean-borda`, `tab:paired-median-borda` | `tables.py`; same files and scope as `tab:paired`, including all additive caps and rule pairs. |
| `tables/inverse-intervals.tex` | `tab:inverse-intervals` | `interval_widths.py`, `tables.py`; same files and scope as `fig:inverse`; measure runs from analysis's inclusive cap intervals with no sub-tick inference. |
| `tables/pivotal.tex` | `tab:pivotal` | `interval_widths.py`, `tables.py`; HELM `inverse.jsonl.gz` fields `odd_median_pivotal`, `median`, and cap units from HELM `audit.json`. |
| `tables/reachability-strata.tex` | `tab:reachability-strata` | `tables.py`; same primary files as Fig. 1, retaining full opponent rosters and grouping targets by original mean rank and the matched/mean-top contrast. |
| `tables/ordinal.tex` | `tab:ordinal` | `ordinal.py`; matched Borda rows of `primary.jsonl.gz`, with exact `k` compared against `incumbent`, `lower` and `upper` by cap. |
| `tables/targeting.tex` | `tab:targeting` | `diagnostics.py`; `targeting_at_optimal.csv`, `targeting_audit.json`. HELM at 10 and Open LLM at 5 additive points; feasible targets only, at each target's own exact minimum budget. |
| `tables/targeting-budgets.tex` | `tab:targeting-budgets` | `diagnostics.py`; `targeting_by_budget.csv`, `targeting_audit.json`. Same caps, common budgets (one quarter and one half of the task count, rounded down) and the entire matched cohort. |
| `tables/roster-pruning.tex` | `tab:roster-pruning` | `diagnostics.py`; `prune_roster_ranges.csv`, opponent counts from `roster_summary.csv`, fixed matched at 5/10/20 additive points. |
| `tables/task-omission.tex` | `tab:task-omission` | `diagnostics.py`; `omit_task_paired_ranges.csv`, all primary additive caps, fixed matched mean–median comparisons. |
| `tables/response-scales.tex` | `tab:response-scales` | `diagnostics.py`; `responses_summary.csv`, matched targets, paired breadth changes with the declared reference per arm. |
| `tables/conventions.tex` | `tab:conventions` | `diagnostics.py`; `conventions_summary.csv`, matched targets, co-first and alternative lattice precision. |
| `tables/identity.tex` | `tab:identity` | `diagnostics.py`; Open LLM `design_summary.csv`, archive alternatives with retained and reselected target cohorts. |
| `tables/sensitivities.tex`, `tables/inverse-sensitivities.tex` | `tab:sensitivities`, `tab:inverse-sensitivities` | `diagnostics.py`; exact direction counts in `audit.json`, `design_audit.json`, `responses_audit.json`, and for the extended table, `conventions_audit.json`. |
| `tables/median-control.tex` | `tab:median-control` | `diagnostics.py`; Open LLM `conventions_summary.csv` (upper median) and `curves.csv` (conventional median and mean at the all-task endpoint). |

Caption semantics and suggested takeaway text: `presentation/CAPTIONS.md`. Tables use `booktabs`; include as `\input{presentation/tables/...}` inside native `table` floats, not in `\resizebox` or a scaled graphic. Figures use `\includegraphics[width=\linewidth]{...}` at the declared 5.5-inch NeurIPS 2026 text width. Source figure fonts are embedded TrueType. `build.py` checks PDF vector text for clipping and type sizes at this exact inclusion width; the minimum for the five primary vector assets is 9.03 TeX pt. To check another placement, pass its actual width in TeX points (72.27 pt per inch):

```sh
python -m presentation.scripts.pdfcheck presentation/figures/reachability.pdf \
  --placed-width-tex-pt 397.485 --min-tex-pt 8
pdffonts presentation/figures/reachability.pdf
```

The eight-point size is an agreed readability target, not a separate NeurIPS rule. The system-built primary layout for sources `bc104a96aacf70dd4910b0b01093503397562c2d` was inspected on pp. 4–6: full-width placed labels measure 9.03 TeX pt, captions and main table body prose are nominal 10 pt, and floats do not overlap or clip. This does not certify later layout revisions; check newly placed floats and captions in the system-built manuscript, not an independent paper build.

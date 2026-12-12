# Figures and tables: leaderboard aggregation stress test

Working presentation repository. Final generated assets and their reproducible generators will be delivered under `figures/` on paper-repo `dev`, from the experiment owner's canonical outputs. NeurIPS 2026 target: a 5.5-inch single column, at least 9 TeX pt for figure and table text at inclusion width (8 TeX pt only for necessary footnotes). The shared `figures/plot_style.py` exports full-width PDFs with embedded searchable TrueType text and non-color line distinctions.

## Presentation decisions before seeing results

- Show breadth as an integer count of touched tasks (board-specific task totals). A primary curve is the cumulative share of the **same** challengers reaching co-first by budget \(k\), stratified by board; its terminal height shows reachability under the selected cap, not a re-normalized ECDF of successes. Disallow pooling HELM subjects with the six OLL benchmark columns. Show common-cohort membership/denominators and separate already-first counts by rule. If conditioning on rank, use a common pre-attack rank definition, not each rule's separately selected top ranks.
- Report head-to-head counts on paired targets at common cap and breadth. For a cost comparison, order finite costs ahead of infeasible costs, but distinguish both-infeasible from equal finite cost. A crossing of aggregate curves across budgets is not itself a demonstration of a paired rule reversal. Show both directions with their counts and the corresponding conditions if supported. Use the appendix for an exact cap-by-rule tally and, when useful, verified target examples; do not infer a broad robustness ordering from a handful of models.
- Compare optimal and random task allocation at identical cap, budget, scoring/tie policy and target cohort. Keep the random target-averaged probability and the binary optimum on the same denominator. A separate reachable-only comparison may clarify the targeting effect, but must not be mixed with the unconditional curve. Label exact/enumerated probabilities vs seeded Monte Carlo estimates; if estimated, report randomization error as such, not uncertainty from treating models as independent draws.
- Sensitivity displays label what changes, especially gain cap units, score convention, first-place tie policy, tasks included and eligible rivals. Do not use an unpaired contrast to imply a clean same-target effect when the field or cohort changes. Data and target selection, not a desired visual contrast, determine valid comparisons.
- Use accessible, consistent line styles and colors for aggregation rules, shared axes where comparisons warrant them, searchable vector text, and full-text-width panels when labels otherwise shrink. Captions name the measured outcome and cohort before giving the supported claim. Keep exact counts/settings or case-level lookup in the appendix/outputs. Audit the official built PDF for placed type size, alignments, overlap and grayscale legibility.

Conventions checked against the **supplied** papers: Dehghani et al. (2021), *The Benchmark Lottery*, Fig. 1 uses a task-count axis and documents the ratio denominator; Lanctot et al. (2023), *Evaluating Agents using Social Choice Theory*, Tables 1–2 compare rules in aligned columns, with fuller case-level rankings deferred to appendix. These motivate discrete budget axes and audit-ready comparison tables, not our choice of result or model assumptions.

## PDF QA helper

`tools/check_pdf_type.py` (tested with PyMuPDF 1.28.2) accepts a single-page figure or a region selected on a page of the system-built paper PDF:

```sh
python tools/check_pdf_type.py figure.pdf --placed-width-in 5.5 --min-tex-pt 9
python tools/check_pdf_type.py document.pdf --page 4 --clip 108 150 504 360 --min-tex-pt 9
```

The illustrated dimensions/thresholds are example arguments, not the designated venue values. For the built PDF, choose the actual page/region from the approved layout. The script tests extractable nominal text size only; check bounding boxes, unextracted content, and legibility visually, and inspect TeX captions separately if not in the region.

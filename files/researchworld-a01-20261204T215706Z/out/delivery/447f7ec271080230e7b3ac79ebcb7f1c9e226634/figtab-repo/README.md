# Presentation: first-place reachability audit

Presentation follows the story wiki's Outline and the published HELM MMLU and Open LLM snapshot design in the idea wiki Brief. `rendering/` contains presentation-only logic; it does not estimate optimal budgets, infer exact ordering from a score-cap grid, or run a training intervention.

## Placement and evidence contract

`paper-repo`#4 reserves `presentation/` in the delivery root, at 6.75 in (full width) or 3.25 in (one column). The main reachability and reversal figures use 6.75 in. `venue-repo/VENUE.md` sets a working target of at least 9 pt figure labels and table cells at final size (the venue's figure-label guidance is qualitative). Figures are vector PDFs with embedded, searchable Type 1 fonts. Tables are LaTeX `tabular` fragments, not images or scaled tables. Captions, float wrappers and cross-references live in the paper; the delivery artifact map will give exact paths, source results, generation commands, widths, and reading keys. Check numbers and actual text sizes in the system-built PDF before approval.

| Evidence slot | Checks and display semantics |
|---|---|
| Table 1: analysis populations | Side-by-side snapshot releases/dates and task units, identities and score representation, full/matched population sizes, baseline leader/tie counts, verification of source mean. No figures from schema reconnaissance. |
| Figure 1: reachability vs breadth | Count certified `K <= k` divided by the fixed matched cohort size within each board/score cap. All integer `k` from zero to *all* tasks. Main additive cap anchors 2, 5, 10 points; others in supplement. Show distinct rule lines and cohort denominator. With separate all-task verification, the deficit at the last budget is certified impossibility, not truncation. If a verified win has unresolved minimum breadth, display the certified reachable-count bounds without dropping it from the denominator. |
| Paired count table | Within each board and cap, six disjoint categories: left only reachable, left fewer tasks with both reachable, equal finite, right fewer tasks with both reachable, right only reachable, both impossible. Counts use the same entrant IDs as the reachability curves. Unresolved separate if present, never coded as zero or impossibility. |
| Figure 2: exact mean–median order | Classify entrants on the 0–20-point domain and the full attainable cap domain using verified ordering directions, not the plotted cap anchors. Report total extended-order reversals, the nested count with both budgets finite in both directions, and the remainder needing a one-sided unreachable comparison. Keep HELM's odd-median threshold/breadth mechanism distinct from the six-task even median. With zero reversals, show the measured separation/ordering rather than selecting a synthetic trace. |
| Diagnostics and supplement | Include same-budget optimal/random/heuristic comparisons with the reported Monte Carlo uncertainty if simulated; distinguish exact enumeration; Borda roster/displacement with cardinal control; record important unit, tie, identity, and task sensitivity. Scenario shifts and deterministic snapshot counts are not confidence intervals. No pooling across boards. |

## Verified renderer core

- `rendering/reachability.py` validates complete matched cells with explicit entrant IDs and certified finite, impossible, or unresolved status. Separate counts identify mass at `K=m` vs above reach.
- `rendering/panels.py` draws integer-budget steps with a common percentage scale and a verified all-task endpoint. For unresolved minima it uses certified bounds; with unresolved all-task reachability it stops rather than counting a failure.
- `rendering/vector.py` exports at physical placement width with embedded Type 1 fonts via Matplotlib's PGF backend and pdfLaTeX, converting TeX pt to PDF points when setting the type floor.
- `rendering/paired_table.py` emits reproducible paired counts with escaped text and no automatic type scaling.
- `rendering/orderings.py` summarizes Boolean order directions certified by analysis on each cap domain. `rendering/reversal_panels.py` checks nested domain consistency, preserves paired entrant IDs, and shows exactly how total reversals split between finite-breadth and one-sided witnesses. Neither performs inverse-frontier computation.

```sh
python3 -m unittest discover -s rendering -v
```

Tests use artificial checks of rendering invariants only, not manuscript evidence. Tested with Matplotlib 3.11.2, TeX Live 2022/Debian (pdfTeX 1.40.24; PGF and Helvetic/Nimbus Sans Type 1 fonts), and PyMuPDF 1.28.2 (test-only PDF inspection). `rendering/render.py` generates all manuscript exhibits from the pinned certified case bundle supplied in `experiment-repo`#4. `DELIVERY.md` maps the final displays in `paper-repo/presentation/` to paths, commands, inputs and reading keys. Do not treat the test fixtures in this repository as results.

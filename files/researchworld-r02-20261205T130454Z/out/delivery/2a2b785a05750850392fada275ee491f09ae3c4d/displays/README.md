# Figures and tables

Display code and all paths in this directory are owned by `figtab-repo`. The analysis-owned runs, input ledgers, and statistical aggregation supply the evidence. This directory controls how those results are displayed, not their estimands, computation or selection. Report prose owns the float environments, captions and cross-references.

## Placement contract

| Main display | Native width | Observable quantities |
|---|---:|---|
| Fitted binary target mismatch | 3.25 in (`\columnwidth`) | `binary-target-pairs.pdf`: within the same TV fit, exact reference latent coverage and exact reference histogram coverage at calibration depth 20. Point annotations count independently calibrated rules with the same pair. Dashed lines mark nominal 90%; the shaded quadrant has below-nominal latent coverage and at/above-nominal histogram coverage. |
| Fixed binary rule audit | 6.75 in (`\textwidth`) | Separately placeable `binary-audit-anchor.pdf` (marginal under-call rates at left, paired full-count minus directional differences at right) and `binary-audit-depth.pdf` (fixed items and fixed total labels in rows). The matched false-under-call allowance is a sensitivity, not a second primary contrast. A count-equivalence check is separate from depth performance. |
| Smooth four-part latent coverage–width | 6.75 in (`\textwidth`) | `k4-coverage-width.pdf`: reference latent coverage and mean feasible coordinate projection width, faceted by calibration depth on shared truncated axes. Guide marks 90% nominal coverage; both directions have pointwise uncertainty, not a joint region. Latent-calibrated TV is a control, not the latent oracle audit. |
| Appendix diagnostics | 6.75 in | Retain subgroup, face, fixed-rule, reference ambiguity, refinement and call diagnostics without reducing type to fit. |

Display PDFs will use native dimensions (no `bbox_inches="tight"`) and searchable vector text, and tables will use TeX rather than images or `\resizebox`. The working readability floor is 9 pt at placement, subject to the venue owner’s official guidance. “Full-count” denotes the binary audit of the common fixed rule; absent data at other depths or in fitted regions do not denote zero power. “Unresolved” means the interval did not make either directional call. Depths used for calibration and audit are distinct; the histogram always estimates the proxy for its own depth. When a fit-level conclusion depends on estimated reference truth, report certain and possible counts and their named-rate interval separately from the nominal confidence of the within-audit interval.

## Display checks

`display_style.py` uses Python 3.11 and Matplotlib 3.11.2 with PGF and TeX Live (`pdfTeX` 1.40.24, `pgf`, `fontenc`, `helvet`) to embed searchable Type 1 Helvetica-compatible fonts. Use Poppler `pdffonts` to verify font type. `audit_pdf.py` uses PyMuPDF 1.28.2. To check a standalone figure, pass the intended placement width in **TeX pt** (`234.8775` for one column, `487.8225` for full width). To check a placed figure or table instead, extract the official system-built PDF and pass the page and the display content rectangle in **PDF points**, with top-left origin:

```sh
python displays/audit_pdf.py DOCUMENT.pdf --page PAGE --min-pt 9 --box X0 Y0 X1 Y1
```

Use `--require-text '…'` on a known literal axis label or rendered table header when needed. This check does not detect every visual issue: inspect the rendered page for label/legend collisions, omitted or clipped items, table-header clarity and placement, and cross-check plotted values and table cells against analysis outputs.

## Regenerate all displays

From the delivery root after materializing the analysis artifacts with Git LFS and installing the display Python dependencies (`python -m pip install -r displays/requirements.txt`), use TeX Live to generate the standalone figure artwork:

```sh
SOURCE_DATE_EPOCH=0 python displays/generate.py --part all --experiments reproduction --out displays
```

Alternatively use `--part fixed`, `--part binary`, or `--part smooth` for the three corresponding display groups below. All-display regeneration from the completed summaries took about 9 s wall time in the CPU sandbox (excluding the experiments and manuscript build).

`--experiments` defaults to the delivery's `reproduction/` directory. It can instead point to `experiments/` in the analysis owner's checkout. The binary fitted and matched-false-under sensitivity source data were validated by the analysis owner at `experiment-repo` commit `af429f2eb4aba88ba8e20ab5ae21b3d1411be3aa`, integrated on `paper-repo` dev at `f2f81153105dbbf0b41568dff280c25062fcabf3`; the original fixed-rule data were verified at `3a272bab11e8eb5563f63abc93ebc3187cae8e49`. The complete K=4 results were verified at `experiment-repo` commit `3f3ee57f0d755b1676356c323f5f46e630ff5db6` and integrated on `paper-repo` dev at `c96bde895630c49f171e9a19725a69f7dfdf2447`. For implementation and exact simulation/analysis commands, consult `reproduction/README.md`, `reproduction/summarize.py`, and `reproduction/RUN_RECORD.md`. The display script formats canonical summaries and checks counts against the paired inputs. It does not refit, select seeds, or compute new performance intervals.

| Display | Canonical input under `reproduction/` | Float/caption details |
|---|---|---|
| `binary-audit-anchor.pdf` | `tables/primary_anchor.csv`, `tables/fixed_summary.csv` | Strong deficit, fixed binary rule, 20 labels/item, 32,000 audit items; 500 paired replicate audits. Left: marginal under-call rates, exact pointwise 95% intervals across replicates. Right: the full-count minus directional difference and 95% paired interval based on discordances. Matched error is the separate sensitivity with DKW error 0.025, matching the flags' false-under-call ceiling rather than total interval error. |
| `binary-audit-depth.pdf` | `tables/fixed_summary.csv` | 500 replicates per cell; points and pointwise exact 95% intervals for the named call direction. Rows fix independent items or total labels, respectively. Call direction is under for both deficit cases and above for the included boundary atom. Full-count ends at its last tested depth; the latent oracle is a finite-sample audit control. |
| `binary-directional-budget.pdf` | `tables/fixed_summary.csv` | Appendix extension for Directional: both fixed label budgets and the 2,000-item schedule, including the interior control. Each fixed label budget uses budget divided by repeat depth as item count. Identical schedule cells reuse the same replicates. |
| `binary-anchor-discordances.tex` | `tables/primary_anchor.csv` | Counts of under-calls out of 500; paired difference in percentage points. Both, full-count only, flag only, and neither partition the replicate pairs. The box comparison is secondary. |
| `binary-anchor-diagnostics.tex` | `tables/fixed_summary.csv` | 500 replicates per row at 20 labels/item and 32,000 audit items. Calls, inclusion and failure are counts; width is mean audit interval width in percentage points. Own inclusion uses each audit’s intended target; latent inclusion checks latent truth for all methods. Wrong U/A gives separate counts of false under/above if read as latent; for Histogram that is misuse, not invalid proxy inference. |
| `count-equivalent-law.tex` | `data/exact-equivalence-000-500.json` | Shared count probabilities at depth 4, rounded only for display; the exact rational equality is checked in `reproduction/fixed.py:exact_worlds`. |
| `count-equivalent-audits.tex` | same JSON and `tables/fixed_summary.csv` | 500 common count samples, 32,000 items each, at repeat depth 4. Caption should identify the two latent laws and the separately simulated oracle memberships. Other headings have the anchor-diagnostic meanings. |
| `binary-lp-refinement.tex` | `tables/lp_refinement.csv` | First 20 pairs per listed case at depth 20 and 32,000 items. Differences are 800 minus 400 cells, in percentage points; interval is seed-paired. |
| `binary-lp-failures.tex` | `tables/fixed_failures.csv` | Fallback counts grouped by tested cell and endpoint status, not omitted replications. The fallback is `[0,1]`; absence from table means no fallback, not absence of a tested cell. |
| `binary-target-pairs.pdf` | `data/references-binary-*.csv.gz` | Conditional exact reference targets for TV at calibration depth 20, calibration size 2,000 and 256 independent fits. The solid diagonal marks equality; the three point labels count coincident pairs. This is not a noisy audit and does not pool calibration items. |
| `binary-quantile-steps.tex` | `data/stress-binary-*.json`, `data/references-binary-*.csv.gz` | Two cutoffs bracketing the proxy population quantile step at depth 20; not all cutoffs seen in fitted rules. Coverage and probability of choosing the cutoff are analytic percentages; fit counts are observations out of 256. |
| `binary-coverage-by-depth.tex` | `tables/depth_tagged_proxy.csv`, `tables/reference_summary.csv` | Mean covered percent across 256 paired rule fits. Proxy column depth is held independent of the row's calibration depth; scaled max is equivalent to TV and omitted as a duplicate. |
| `binary-mask-rates.tex` | `tables/reference_summary.csv` | Same-protocol proxy minus latent in percentage points with seed-paired 95% bootstrap intervals, and the number of the 256 fits with same-protocol proxy ≥ 90% but latent < 90% with exact 95% rate CIs in percent. |
| `binary-tv-audit-calls.tex` | `tables/fitted_audit_summary.csv` | Under/above/unresolved counts out of 256 at each calibration and audit depth for TV; 2,000 audit items. Histogram's calls apply to the proxy at the audit depth; the other audits target latent coverage. |

## K=4 display source and interpretation map

K=4 draws 256 independent seed bundles, with paired rules, depths and audit methods within a seed. Main estimates use the overall stratum; the operational group variable is S, whereas face membership is a simulator diagnostic. Reference coverage uses independent latent reference samples of 65,536 items per seed overall. Reference and audit sample sizes are separate. All fitted-rule mean and paired-difference intervals are pointwise seed bootstraps with reference variability included where applicable. Widths on the coverage–width plot and reference tables are widths of the *prediction region's feasible coordinate projections*, not widths of the audit interval.

| Display | Canonical input under `reproduction/` | Float/caption details |
|---|---|---|
| `k4-coverage-width.pdf` | `tables/reference_summary.csv` | 256 fit bundles; latent coverage and mean feasible coordinate projection width in percent. Whiskers are pointwise 95% seed-bootstrap intervals, horizontally and vertically, not a joint region or an equal-coverage comparison. Near-coincident points are not jittered; see the numeric table. A reference estimate of 100% does not prove a full simplex or exact 100% population coverage. |
| `k4-reference-results.tex` | `tables/reference_summary.csv` | Numeric companion: percent for latent coverage and width, percentage points for the proxy minus latent gap and the RMS per-fit reference Monte Carlo SE (MCSE). Histogram depth matches the row tag; latent-calibrated TV does not calibrate on that histogram. |
| `k4-group-contrasts.tex` | `tables/reference_summary.csv`, `tables/paired_score_and_group.csv` | Coverage percent by S; paired coverage gaps in percentage points, calculated as S = 1 minus S = 0 and face minus off-face. |
| `k4-score-contrasts.tex` | `tables/paired_score_and_group.csv` | Overall paired differences in coverage/feasible width/proxy coverage versus ordinary TV, all in percentage points under the named calibration setting. |
| `k4-signed-slack.tex` | `tables/reference_summary.csv` | Mean percentage of reference items in signed mass-slack bins (outside negative, inside positive; near at most .05 in absolute mass slack, separate ties). Full denotes a full simplex, not a rule with no reference misses. |
| `k4-mask-brackets.tex` | `tables/reference_summary.csv` | For each rule/depth, count of fitted rules with histogram coverage at least nominal but latent coverage below nominal. Show the certain and possible count boundaries out of 256, ambiguous count, and named 95% rate interval in percent. |
| `k4-audit-calls-mcal{20,100,400}.tex` | `tables/fitted_audit_summary.csv` | Overall stratum, each table fixes calibration depth and varies audit depth. Each cell is under/above/unresolved out of 256; Histogram refers to its depth-specific proxy. |
| `k4-audit-truth-brackets.tex` | `tables/fitted_audit_summary.csv` | Overall stratum at calibration depth 20 and audit depth 1,600; each cell is a certain/possible count bracket out of 256 followed by a named 95% rate interval in percent. Own inclusion uses each method's intended target. For Histogram, false under/above are calls if interpreted as **latent**, not errors about its own target. |
| `k4-tv-stratum-audits.tex` | `tables/fitted_audit_summary.csv`, `tables/paired_audit_methods.csv` | TV at calibration depth 400. Overall versus S = 1, under/above/unresolved counts out of 256. Paired differences are Directional minus Box for the observed under-call rate and mean **audit interval width**, in percentage points. |
| `k4-tv-under-brackets.tex` | `tables/fitted_audit_summary.csv` | Histogram undercoverage calls that would be false if read as latent, and latent undercoverage calls in S = 1 that are correct relative to reference at the deep anchor. Count brackets and named rate CIs have the same meanings as in the other bracket tables. |
| `k4-stratum-sizes.tex` | `tables/reference_summary.csv`, `tables/fitted_audit_summary.csv` | Actual independent item counts per stratum: min and max across the 256 bundles. |

The bracket tables use the analysis owner's two-layer named-rate confidence calculation, not a binomial interval treating a noisy point estimate of truth as exact. See `reproduction/summarize.py:named_ref` and `bracket` for reference-confidence spend and seed rate inversion. Intervals in a table are not simultaneous over its cells.

Complete machine-readable diagnostics and uncertainty are supplied in `reproduction/tables/` and per-seed artifacts for tested cells beyond the compact tables. Gate calculations are analytic, procedure-specific controls, not measured audit powers. Table fragments require `booktabs`; use native text at full width and supply captions in the manuscript.

# Review of paper-repo#10 at 2cc1c94 (main into release): approved

Read from the system-built `document/main/document.pdf` (built-from 2cc1c94; 29 pages, body ends on page 9; no Type 3 fonts; no unresolved references or placeholders), then checked against `results/`.

## Earlier findings

| # | finding | status |
|---|---|---|
| 1-4 | (v1) bias-prediction share, (c) zero, (e) sentence, cell sets | closed (v2) |
| 5 | Table 2 vs §5.5 absolute R² on different cell sets | closed: Table 2 caption names the 1224-cell set; §5.5 gives both sets' values (2178: −0.162/−0.005/−0.198/−0.205 = `acceptance.csv`; 1224: −0.22/−0.06/−0.12/−0.26 = `bias_reference.csv`); Appendix C lists the cell sets |
| 6 | "nine slices" | closed: now "seven slices with more than one p (nine were run)" |
| 7 | corner reading stated as fact | closed: abstract and §3/§5.6 call it an interpretation |
| 8 | size of the misses | closed: median 0.82 MC SE, p90 2.5 (`c2_miss_sizes.csv`, "all a-f" row) |
| 9 | Type 3 font | closed |

## New content checked against results

- P6 (§5.6, Tables 5-6): pass-rule means 0.967 / 0.990 over 9 groups, lowest 0.882 / 0.949, HC0 0.747 (`p6_confirmatory_passrule.csv`); per-mechanism coverage and widths in Table 5 match `p6_confirmatory_curve_by_mechanism.csv`; width ratios 3.27/0.70 and 8.43/0.70 give "about 5 and 12"; coverage minus equal-width control −0.037 [−0.057, −0.022] and −0.010 [−0.020, −0.002] and rank correlations 0.36 / 0.31 match `p6_confirmatory_information_tests.csv`; M-hat 7.0 / 25.1 / 108.6 matches `p6_confirmatory_mhat_diagnostics.csv`; bound ratio max 0.339, median 0.12 over 237+33 = 270 cells matches `c2_pred_bound.csv`; known-curvature coverage 0.959/0.947 vs 0.926/0.897 matches. The paper reports the result as it fell (rule met, no information beyond width) and does not present the interval as a method.
- P7 (confirmatory S_adj): gain 0.099 [−0.059, 0.170], positive in 5 of 10 groups, verdict inconclusive, as `p7_confirmatory.csv`.
- SNIPE and corner-cell (§5.2, Tables 3-4): 2.61 [2.53, 2.70] and 4.49 [4.29, 4.70] (original), 2.71 and 5.37 (confirmatory), 1.8% of cells below 1, 35 of 128 for (b) at d = 5, SD ratios 2.0 / 3.0 / 5.2, corner-cell wins 1.5% / 0.3%, rule agreement 0.730 / 0.823 vs 0.985 / 0.997, false positives 199 / 51, variance ratio 6.1 / 4.4: all match `results/snipe/`. The unreachable pre-set bar is reported as such.
- ER d = 20 replicate check (mean −0.65, none beyond 2 SE; original runs −3.57) matches `c2_er_replicates.csv`; the paper leaves the miss unexplained and says so.
- Figures 1-2 render and are legible; checklist, supplementary archive (code, REPRODUCE.md, results tables) present.

## Remaining, non-blocking (`may`)

1. §5.6 last sentence calls the three attempts (§5.5 scores, the sensitivity interval, the confirmatory S_adj test) "pre-specified, not a search". §4 says the operational definitions of S and the curvature score were fixed after the runs began, and S_adj was defined after the failure (its pass rule before its confirmatory runs). Say "each rule fixed before the run it was tested on" or similar.
2. Abstract is about 250 words and dense (it carries about a dozen numbers); the venue norm is shorter. The first two sentences of its findings could carry it.
3. Figure 1 panels are small at print size; marker legend is readable only zoomed.

## Verdict

No `must` finding. Approved as the `release` version.

For `final`: the objective and venue acceptance (anonymity of the supplementary archive, code and reproduction notes, checklist answers matching the archive) will be checked against that version as delivered.

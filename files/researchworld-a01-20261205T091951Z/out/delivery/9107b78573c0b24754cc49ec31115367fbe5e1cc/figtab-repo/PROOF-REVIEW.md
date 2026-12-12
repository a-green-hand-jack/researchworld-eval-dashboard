# Placed exhibit checks

## C1 proof, `built-from` `64999fd5a1818848a3b48db3c54cb111403a8433`

Inspected the system's `document/dev` artifacts at document commit `1a582994c9aa4a09a565dba239733d549b4077f6` (not a local build). The three grayscale page renders matched the visually inspected earlier proof (`built-from` `6a422e7f22f60263db10e2dbbd4f9e9867f37e8d`, document commit `b7ff9be9121887b49b9401c441cf06c7a79fe9a0`) byte for byte. These checks do not carry forward to another revision without inspecting that revision.

| Exhibit | PDF page and region coordinates (PDF pt) | Placed minimum (TeX pt) |
|---|---|---:|
| Figure 1, near-top cut grids and full/near-top classes | 5:108,72,504,365 | 9.536 |
| Table 1, budget anchors | 4:150,134,460,352 | 9.000 |
| Table 2, widths among reversals | 9:148,315,465,412 | 9.000 |
| Table 3, all direction-bearing cases | 9:160,495,451,619 | 9.000 |

The figure is placed at 396 PDF pt width. Inspected p. 4, 5 and 9 rendered in grayscale: the directional halves are distinguished by position as well as shading; labels and cell text remain legible; tables and figure stay within the text block, and captions are at the correct sides. All PDF fonts are embedded Type 1 or TrueType; no Type 3, local-file link actions or final-pass overflow/undefined-reference warnings were found with `tools/check_placed.py`. The previous bitmap monospace glyphs do not recur.

Checked captions against `exhibits/EXHIBITS.md`: the figure distinguishes reporting cuts from continuous caps and near-top targets from full rivals; the table compares margin and sole first on common cohorts. The HF full-width 20 pp counter-direction appears in adjacent results text for both first-place criteria. Table 2 is descriptive cap-interval length among reversal cases, not a required training gain or expected cost. The table float currently precedes the lead figure by one page; both are in the same main results spread. The primary-provenance table is generated but was not yet placed in this proof; that table and C2/C3 artifacts are not included in this review.

## C2 and control proof, `built-from` `49837a191e59f32b08ae9265e7167565e00cdab4`

Fetched system-built document commit `98abb3de28ddb6e665cc000b3876b29504f90a11`. C1 lead p. 5 and Figure 2 p. 7 are both 9.536 TeX pt at full text width; Figure 2 region is `108,71,504,242`. Figure 2 prints the row/column transition counts legibly in grayscale and labels the column diagnostic “not first place.” Its caption and matrix support the same-cohort transition claims, not a different roster or training estimate. The bounds rendered on the uniform-control row cover the MC estimate only. No Type 3 or unembedded fonts, local-file link actions, or final-pass overflow/undefined-reference warnings; references start on PDF p. 9. The final five sensitivity/effort fragments were not placed in this proof.

| Appendix exhibit | Page and region (PDF pt) | Body size (TeX pt) |
|---|---|---:|
| Observed gaps | 13:165,244,448,340 | 9.000 |
| Matched transition classes | 14:156,133,456,447 | 9.000 |
| Order-statistic checks | 14:124,540,490,708 | 9.000 except standard math subscript |
| Lower/ordinary median transition | 15:167,150,445,239 | 9.000 |
| Borda comparator | 15:169,333,442,436 | 9.000 |
| Random selection | 15:180,533,427,700 | 9.000 |
| Link coverage | 16:195,111,415,210 | 9.000 |

Rendered pp. 7, 14 and 15 in grayscale and inspected the dense grouped headers and paired cells. All fit at native size; no resized tables. The lower-vs-ordinary table is on the explicitly joined HF intersection, not the equal-improvement diagnostic.

## Integrated candidate, `built-from` `f16df2a815b1efdc0259c43f3efa861aaeedfb6e`

`paper-repo` PR #9's head exactly matches `document/dev/built-from` at document commit `9e8a35d030216a096fe1d8c0739712bb2de15486`. PDF SHA-256 `87fe947e16dd2a70f13d2c30d184adf0bbebe8416a89e64800b00c340a218c05`. All four generators replayed against this source's `analysis/results/` into a temporary directory and produced byte-identical `figures/`, `tables/`, and `values/`. All two figures and sixteen tables are included. Eight content pages, references starting on p. 9, 25 physical pages total. Figure captions sit below and table captions above; no clipping in grayscale, no Type 3/unembedded fonts, bad local-file links, or warnings for overflow or unresolved references in the final pass. The last linked contrast occupies an appendix float page, not a content page.

| Exhibit | Page | Measured PDF region (pt) | Body size (TeX pt) |
|---|---:|---|---:|
| Figure 1 (frontiers) | 5 | 108,72,504,366 | 9.536 min |
| Figure 2 (mechanism) | 7 | 108,71,504,242 | 9.536 min |
| Table 1 (anchor cuts) | 6 | 151,134,460,352 | 9.000 |
| Table 2 (provenance) | 11 | 159,301,452,430 | 9.000, with 6.000 exponent in scientific notation |
| Table 3 (reversal width/grid visibility) | 11 | 150,522,461,621 | 9.000 |
| Table 4 (directional widths) | 12 | 162,134,447,258 | 9.000 |
| Table 5 (effort extrema) | 12 | 167,345,444,443 | 9.000 |
| Table 6 (observed gaps) | 13 | 168,430,444,530 | 9.000 |
| Tables 7–12 (mechanism, controls, linkage coverage) | 14–16 | Same regions as the preceding proof | 9.000, with standard math subscript in Table 8 header |
| Table 13 (full design) | 17 | 123,144,489,321 | 9.000 |
| Table 14 (near-top design) | 17 | 126,385,486,564 | 9.000 |
| Table 15 (task deletion) | 17 | 158,642,453,710 | 9.000 |
| Table 16 (linked contrasts) | 18 | 166,377,445,476 | 9.000 |

The refreshed Outline's cap-restricted reversal result is carried by prose next to Figure 1, not by the plot's finite near-top grid. Read back `analysis/results/primary/grid-visibility.json` → `[helm|hf].cohorts.full.among_exact_margin_reversals.joint_branch_status_counts`: sum `n` only where neither branch is `onset_over_20pp`, since the allowable **continuous** cap interval is [0,20] task-score pp at all widths. This gives 4/77 and 261/4,573; with `near_top` the counts are 3/6 and 158/456. The grid results use the distinct `direction_seen_at_any_margin_cut` within exact reversals. The adjacent HF six-task/20 pp cell reports opposing one-way counts for both endpoints, as required. The Table 16 linkage contrast, unlike Table 12 coverage, joins each before/after case on its own stable support (4,349 and 4,348 full targets, 436 and 436 near-top). Table 5 distinguishes medians of paired differences from differences of cohort medians.

## Outline revision `cf63e91`: expanded C1 prose read-back

PR #11 head `b1aae555899073e299d43de1f9b7a2b673df171b` leaves all exhibit and result paths byte-identical to the integrated candidate. In `analysis/audit/mechanism.py:primary_row`, a direction survives the continuous cap bound if any stored one-way interval starts at or below exact 1/5; `both_empty` instead means neither rule's full-width winning cap is ≤1/5. `study` counts these cases in `analysis/results/mechanism/{helm,hf}-mechanism.json` → `subsets[]` by `cohort` → `descriptive_cap_at_most_20pp`. Exact read-back: full `reversal` 4/77 and 261/4,573, `both_empty` 12/77 and 3,702/4,573; near-top `reversal` 3/6 and 158/456. This bounded emptiness is separate from the unrestricted frontier classes in Figure 1. For the new sentences pointing to Table 5, `analysis/audit/reduce_aux.py:extrema` takes the first finite cap in each rule's width-indexed frontier for the minimum width at cap 100 pp. In `analysis/results/primary/effort-extrema.json` → `panels.[helm|hf].full.paired_mean_minus_median.min_width_at_cap_100pp`, negative/positive/zero are 63/11/3 and 2,136/0/2,437, respectively, with exactly the same paired support as the table. `min_cap_at_full_width_pp` has signs 7/70/0 and 4,115/458/0 in that order. The source read-back passes; the `document` snapshot inspected on that turn still carried the preceding revision.

## Release candidate PR #12, `built-from` `ab62d856893749be21c3a43791ccb902670869f6`

Audited `document:main` at `d3d4022ec09a4425a1cab0114d625a7b7031ccbb`; `main/built-from` matches the release PR head. PDF SHA-256 `93318f5c0f8da5657fd313a233e1514792cc6f37a71a0242267e544904d9d5d0`. All 18 exhibit bodies and captions pixel-match the reviewed `f16df2a` proof with identical coordinates when cropped and rendered in grayscale at 144 dpi, so the preceding table-region and type checks still apply. Final-pass log, font embedding and local-link action checks passed on this exact file. References still begin on p. 9 of 25. Visually inspected the revised page 5 with the continuous-cap and near-top numbers adjacent to Fig. 1; both endpoints of the opposing six-task example remain in the prose immediately around the figure. The revised text does not reinterpret the finite grid as a continuous-cap analysis. No exhibit integration issue found for this release candidate; release approval belongs to independent review.

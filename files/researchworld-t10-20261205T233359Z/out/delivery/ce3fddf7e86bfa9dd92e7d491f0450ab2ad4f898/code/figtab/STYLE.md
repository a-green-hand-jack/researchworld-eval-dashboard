# Figure/table style (applies to all main-text figures and tables)
- Size: figures made at the final printed width (single column or \textwidth, set by venue-repo), so type is never rescaled; venue ICML 2027: column 3.25 in, full width 6.75 in, text height 9 in; text prints at 8 pt target (floor 7 pt), lines >= 0.5 pt, no title in the graphic (caption is the title), every axis labelled, legend names each curve, no text on grey.
- Vector PDF, embedded fonts (Type 42), no Type 3.
- One claim per figure; the caption (written by paper-repo from `captions/*.md` here) says what is shown and what to see.
- Uncertainty always drawn (CI over repetitions), reference line at 1 for ratios / 0.95 for coverage, same method = same colour+marker in every figure; colour-blind-safe palette, redundant with marker/linestyle.
- Tables: booktabs, best per row in bold only where the CI separates, numbers carry ± MC error, units/definitions in the column header.
- Coverage is always shown with its MC interval and failing cells (upper bound < 0.95) are marked, never dropped; widths are raw and paired ratios; oracle-calibrated widths are a labelled diagnostic. Primary contrasts show the adjusted CI; exploratory cells are marked as such. Claims are per dataset (no cross-dataset averages); cells not run appear as "not run".
- Main-text budget (venue): 4 figures (Fig 1-4), 2 tables (Table 1 coverage, Table 2 widths/ablation); Table 3, Fig 5 and per-cell tables go to the appendix. Tables: booktabs, \small, `table*` for wide ones.

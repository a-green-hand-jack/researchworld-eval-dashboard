# Exact-power placement QA — interim system build

Inspected `paper-repo:document` `dev/document.pdf`, `built-from` `9bccdaea24a987c482c8fe134ec4dd95a4062de7`. This is an interim build with exact-design evidence only, not a candidate review or a check of pending real/synthetic figures.

- Figure, page 5: the included vector's complete text layer matches `figures/design-power.pdf` at 396.01 PDF bp width (conversion roundoff), minimum lettering 10.00 PDF bp. Embedded DejaVu Sans TrueType, no Type 3. Both facets, tick labels, nominal target and legend render without clipping or collisions. The caption attaches hypothetical fixed-count scope, comparisons, denominators, rounding, scenario aggregation and the 80% design criterion.
- Budget table, page 8: caption above, 9.86 PDF bp at its checked anchor, one panel with all three designs. Checked the direct SRS cell for +2 pp: the committed grid reaches 80% first at 1,440 of 1,920 items, which renders as `1,440 (75.0%)`. Column headers preserve direction and caption restricts the minimum to the tested grid. No clipping. Main page 5 has surplus blank space in this incomplete build; revisit float placement once all results are in.
- No PDF link actions to files were present in this build; recheck when the official checklist and final references are placed.

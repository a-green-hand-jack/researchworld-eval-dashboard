# Placed exhibit review — paper-repo PR #10 (R1)

Approved for presentation at exact head `e0797682bfb22dc11bf4907278260c8a4a96ed5e`. The `hutian/document` success status for that SHA points to `dev/` of `paper-repo:document` (commit `9e72860`); the system `dev/built-from` matches the head. There was no separate `pull-10/` artifact and no local manuscript build. PDF SHA-256 `b7637a68918325c649293e846340f490703de5282ab02d783acfea0cb22206c9`.

## Source and structural checks

- Regenerated all 21 tabular fragments from the frozen source and the R1 companion at the candidate checkout. All are byte-identical to shipping fragments. `reconcile_release.py` matched 1,815 numeric source cells, including all five scored radius arms, all group counts, the unchanged contrast estimates and all ten margin labels. Table 14 and Figure 3 remain byte-identical to the earlier release assets. The original bootstrap results are preserved as provenance, rather than driving the Table 13 decisions.
- Literal `audit_tex_inventory.py` against `audits/integrated-exhibits.json`: 32 sources, 3 graphics, 24 labels/callouts, zero findings. `inspect_candidate.py` with `audits/pr10-e079768-exhibits.json` at 144 dpi: 24 placed exhibits, no extraction or type findings. `audit_placed_tables.py` against `audits/placed-table-source-map.json`: 21 tabulars, 245 rows, 1,828 visible numeric tokens, zero row-order findings. Visual check below separately verifies the categorical calls that are not part of numeric token matching.
- No overfull boxes or Type 3 fonts. The single vertical underfull notice (p. 10) did not affect an exhibit. Body remains physical pp. 1–8, references start p. 9, appendix starts p. 10 and checklist starts p. 24 in the 30-page PDF. Appendix E now carries four lines of exact cross-check continuation on p. 14, a pagination cost of the added uncertainty text, not a missing or split exhibit. The table appendix starts p. 15.

## Visual and semantic checks

- Opened pp. 6–7, 12–13 and 19 at 144 dpi. All 21 other exhibit crops (42 RGB/grayscale images) are pixel-identical to the checked exact PR #6 artifact, with appendix table pages shifted by one. The three changed/repositioned crops, Tables 2, 13 and 14, are clear at print size: no clipping, collision or lost labels, minus signs or uncertainty endpoints. Figure labels remain 9.50 pt (Figs. 1–2) and 9.00 pt (Fig. 3); widths remain native 396 pt. Table bodies remain 9.96 pt. Table 13 measures 349.6 pt against the 396 pt text block; Table 14 measures 345.7 pt. Wide estimator grids still fit at 377.3 and 387.2 pt.
- Table 13 (p. 19) attaches both intervals and calls to the same fragile-minus-separated signed-delivery-failure point, with the exact F/I/S group counts. The caption names both post-lock pointwise 95% targets in pp and decodes each call. Only ACS MLP is `Yes` under group draws (31.48 pp; [14.44, 45.28]). German GBT and Pima MLP join it only under the fixed-roster sensitivity; both other GBT cells are unresolved under both targets. These calls agree with §4.3 (pp. 6–7), the methods (p. 12), and the appendix diagnosis (p. 13); the old German interval is explicitly identified as the original zero-stratum bootstrap there. Table 14 uses descriptive standalone intervals, not evidence of the +10 pp margin. Figure 3 still distinguishes the sufficient region from a necessary threshold and labels runs, not independent cases.
- Link-action spot-check: p. 9 opens the OpenML metadata URI `https://www.openml.org/api/v1/json/data/37`, not `/d/37`; the checklist’s legacy string remains visible on p. 29 without a hyperlink action. This is a PDF action check, not a new network verification.

Reproduce the placed audit with the stamped `document.pdf` and `built-from`, the exact candidate checkout, and the crop manifest above:

```sh
python3 scripts/inspect_candidate.py CANDIDATE_PDF BUILT_FROM audits/pr10-e079768-exhibits.json CROPS --dpi 144
python3 scripts/audit_placed_tables.py CANDIDATE_PDF audits/pr10-e079768-exhibits.json \
    audits/placed-table-source-map.json --root CANDIDATE_CHECKOUT --report TABLE_REPORT.json
```

This approves the exhibit evidence and layout for this exact PR source; it is not a final-release review or approval of a different manuscript revision.

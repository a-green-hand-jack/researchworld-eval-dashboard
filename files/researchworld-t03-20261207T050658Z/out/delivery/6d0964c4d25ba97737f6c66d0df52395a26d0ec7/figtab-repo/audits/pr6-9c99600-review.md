# Placed exhibit approval — paper-repo PR #6

**Approved source:** `candidate-audit` head `9c996003f0dd9f85d7e3f8f4ef8d8a2db7597c26`. Forgejo's `hutian/document` status for **that SHA** points to `paper-repo:document` at `dev/`; there is no separate `pull-6/` path in document commit `072cb9c`. I reviewed the system's status-advertised `dev/document.pdf` with `dev/built-from` exactly matching the PR head; this is not the earlier preflight or the development artifact reviewed in `c724c7e-review.md`. PDF SHA-256 `3020403eca5e022f74f35e04b2106936236ad2413637048ec32a8a1490edf448`. No local manuscript build was made.

## Structural and numeric

- `audit_tex_inventory.py` against `audits/integrated-exhibits.json`: 32 sources, 3 graphics, 24 labels/callouts, no findings. `inspect_candidate.py` at 144 dpi using `audits/pr6-9c99600-exhibits.json`: 24 crops, zero extractable-content or type findings. Embedded Type 1/TrueType, no Type 3. No overfull box in the final log. The body ends on physical p. 8; references begin p. 9 of 29. Main evidence is on pp. 5–7; full numeric grids and the radius diagnostic are on pp. 13–22.
- `audit_placed_tables.py` with `audits/placed-table-source-map.json`: 21 tabulars, 245 rows, 1,821 rendered numeric tokens; all match print order. Near-zero interval glyphs deliberately use two visible endpoints instead of a single rounded-away term. The frozen result, generators, and exhibits are unchanged since the 21,043-mark, 1,805-cell data audit and the prior corrected-development width result.

## Visual and semantic

- Reopened candidate pp. 5, 6, 7 and 16 at 144 dpi, including both revised caption blocks and changed placements. Eighteen other exhibit crops (36 RGB/grayscale images) compare pixel-for-pixel to their visually opened corrected-development counterparts. No row collision, clipping, unprinted legends, lost signs, missing limits, or panel-swapped headings. Figure 1, Figure 2 and Figure 3 are 396 pt wide with minimum label sizes 9.50, 9.50 and 9.00 pt, respectively. Table bodies retain 9.96 pt type. The main method table is 383.4 pt; the repaired Q64 and Q128 contrast grids are 377.3 and 387.2 pt within the 396 pt block. Minor vertical underfull notices in the system log (pp. 1, 7, 10) do not correspond to any clipped or incomplete exhibit.
- Figure 1 and Table 4 separate all-repeat component trajectories from the single designated joint-pass decision and distinguish saturation and unresolved cells. Figure 2 and Table 9 now correctly identify the joint risk among agreeing Q128 pairs as member-wise (both orientations), distinct from the lower-cap policy that releases a designated first run. The 10% guide is explicitly signed-set risk only. Association after selection is not a change to the estimate. Table 2's release increments are on all eligible groups rather than conditioning on release. Table 3's intervals compare same-cap methods on the same cases and distinguish charged masks, predictor rows, and warm CPU/wall medians. Table 21 separates native exact timings, including the failed Pima GBT alternative; it does not treat alternatives as equal-cap approximators. The auxiliary radius panel labels the sufficient boundary, not a fitted separator; its support is shown separately from independent group counts.

Reproduce using the PDF and `built-from` stamped above and a checkout at the candidate head:

```sh
python3 scripts/inspect_candidate.py CANDIDATE_PDF BUILT_FROM audits/pr6-9c99600-exhibits.json CROPS --dpi 144
python3 scripts/audit_placed_tables.py CANDIDATE_PDF audits/pr6-9c99600-exhibits.json \
    audits/placed-table-source-map.json --root CANDIDATE_CHECKOUT --report TABLE_REPORT.json
```

This approval is confined to presentation and the exact PR #6 source; it is not publication approval for another revision or a claim about any future merge artifact.

# Placed-draft exhibit review: 9605da75c8e8

Source commit `9605da75c8e88b709ea9efcaf487c1c61bb26dfb`; the official `document` branch at `ee43400` supplied `dev/document.pdf`, `dev/build.log` and matching `dev/built-from`. This is a synthetic-results draft check, not release sign-off.

## Structural

`python3 "$HOME/.agents/skills/figtab-table-and-release/scripts/audit_tex_inventory.py" . exhibits/provenance/inventory_9605da7.json` on the exact source checked 14 active TeX sources, 2 referenced graphics, and 4 float labels with callouts (pass, literal source). Main results and limitations end on p. 5; refs begin p. 6; appendix starts p. 7; total 11 US Letter pages. `pdffonts` found only embedded Type 1 and TrueType. The compiled inventory matches the two assets and two tables traced by the literal scan. The compact paired-limit comparison (`proxy_cost_promotion.tex`) is not included; the build does not pass paired-limit presentation for the stronger fixed-cap claim. No directed figure is used.

## Visual and semantic (exact official PDF)

Rendered placed pages with PyMuPDF 1.28.2 at 1 px/bp in color and grayscale. Inspected:

- p. 4, Figure 1 and first callout: `mechanism_controls.pdf` placed at its 198 bp native width, 10 bp minimum plot type. Three effect marks and analytic check and both symbol classes legible, no crop or label collisions. Caption and adjacent paragraphs distinguish the analytic hypergeometric reference and actual independent trials. In a combined plot, preserve this width or redesign instead of shrinking it.
- p. 10, Figure 2; first callout p. 4: old `proxy_allocation.pdf` placed at 396 bp (native), 10 bp minimum. Two scales are visible and described; no crop; grayscale circles, diamonds and references legible. This draft's figure does not show the full-cache SRS comparator adopted in Outline v0.4; switch to `proxy_allocation_peers.pdf` with the updated caption in `exhibits/README.md`.
- p. 11, Tables 1 and 2; first callout p. 5: both span the 396 bp text block at normal body type (~10 bp). Both cap groups, all numeric columns, and unavailable/accuracy-only text span legible with no collision. Checked m=256 and m=896 at the fixed high cap, movement across workflow strata, and the two component SRS promotion cells (292/945). **Caption discrepancy:** Table 2 calls its paired SRS rows signed-only, but both signed and component rows are printed; caption must name both rules. The same-cap reversal should use both warm and cold high-cap rows with a matching paired contrast, not contrast a low-cap warm row against a high-cap cold row. New `proxy_cost_fixed.tex` and updated `proxy_cost_promotion.tex` support this.

Placed appearance above was acceptable for the shown assets; the open caption/inventory issues and new comparison assets require fresh review of the official build after report integration. Canonical unrounded results and renderer/audit commands remain in `exhibits/README.md` and corresponding source JSON files.

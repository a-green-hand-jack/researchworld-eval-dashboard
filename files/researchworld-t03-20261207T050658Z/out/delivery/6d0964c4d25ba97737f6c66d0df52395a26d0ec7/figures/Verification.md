# Exhibit check record

**Input:** `experiments/results/{lock.json,summary.json,trials_scored.parquet}` staged at evidence revision `b48a96aaaa2e2ca0d25c0588fc0e535c53a0e2ea`. Fingerprint `6b667b37985b03baa6d9686dc83f1997cd902c497e0bf3749e108ad4d84b39eb`. Native costs map to the separate `native` records: `trials_scored` is the approximate-trial evidence, not the native-trial roster. Generation commands are in `figures/README.md`.

## Structural and numerical checks (real inputs)

After generating the four outputs into `$OUT`, run the ResearchWorld bundled validators (these are checks, not renderer dependencies):

```sh
SK=/hutian/.home/.agents/skills
for stem in one_shot agreement radius; do
    python3 "$SK/figtab-statistical-displays/scripts/audit_panels.py" \
        "$OUT/provenance/$stem-expected.json" "$OUT/provenance/$stem-observed.json" || exit
done
for formatted in "$OUT"/provenance/*/formatted-*.csv; do
    digits=${formatted##*-}; digits=${digits%.csv}
    python3 "$SK/figtab-table-and-release/scripts/audit_cells.py" \
        "${formatted%/*}/unrounded-$digits.csv" "$formatted" --digits "$digits" || exit
done
python3 figures/scripts/reconcile_release.py experiments "$OUT"
```

- **Panel parity:** 80 one-shot marks, 35 agreement marks, and 20,928 radius marks; all pass. The profile validators compare the rendered artists against keyed analysis rate objects, including interval type and bounds where shown. Radius is keyed to the scored case and repeat, not to a tabulated marginal. There are no non-plottable radius rows in this realized selector; the generator still exports their keys if they occur.
- **Cell parity:** 38 table/precision checks totaling 1,805 numeric values; all pass. These check support/unit identity and display rounding. Actual endpoints come from the keyed analysis arrays, not the printed table. Shared-cap method rows join to the same cap, fit and method cost row rather than to a similarly ordered item. The native table shows 153/154 valid for the Pima GBT alternative, separate from 154/154 enumeration.
- **Independent release reconciliation:** all 73 rate arms, 49 method and eight budget contrasts, eight designated-seed cells, five agreement cells, ten policy arms, ten native exposures and 1,805 cells match the case and terminal exports / independent source lookups; the compiled release does not inherit this as placed approval. All staged vector assets and table fragments matched their shipped byte contents with `cmp`.
- `audit_diagram.py` **not applicable:** there is no diagram, graph, causal arrow or worked trace. The radius equality line is an analytic layer of a statistical figure.
- `audit_tex_inventory.py`: first full source (`paper-repo` `cf3e7fe`) passed for its literal inventory (11 sources, 3 graphics, 4 exhibit labels/callouts). The integrated source checked at `f62ee19` passed for 32 sources, 3 graphics, 24 exhibit labels/callouts against `figtab-repo:audits/integrated-exhibits.json`. These are source checks, not TeX expansion, layout or readability. No local manuscript build was made.

## Visual checks (standalone art, not placed approval)

`pdftoppm -r 135 -singlefile -png` rendered all three study PDFs, which were opened at native aspect. No clipping of endpoint ticks, row/anchor text, symbols or legends. The agreement risk columns were separated from the coverage scale and rechecked to resolve estimates near zero; no mark or interval was dropped. `pdfinfo` reports width 396 pt for all three and heights 198.65 pt (one-shot), 165.65 pt (agreement), 298.8 pt (radius). `pdffonts` confirms embedded CID TrueType in the vector graphics. Standalone visual review is not a check of TeX layout or float placement.

## First integrated system build: findings, not sign-off

`paper-repo:document` build stamp `84053dc6b611a765f21d22de85b5c41b49922d73`, 29 Letter pages; body through p. 8 (references start p. 9). I opened 144-dpi color and/or grayscale crops on pp. 4–7, 13 and 19 from that system PDF. All three vector figures are placed at native 396 pt, with 9.50 pt labels in Figs. 1–2 and 9.00 pt minimum in Fig. 3. Color and grayscale preserve the shape keys and all ticks/labels; the inspected main table crops were readable (smallest extracted type 9.96 pt panel, 9.86 pt estimates). Embedded Type 1/TrueType, no Type 3. The older method table in that build contains only rows and wall time; its updated version also shows charged masks and CPU.

- **Not passed:** on p. 19, the 64- and 128-mask appendix contrast tables exceed the 396-point block (stable log: 1.17 pt and 21.05 pt overfull; longest row is the Q128 K10 triple of negative intervals). Narrowed the three contrast fragments' local column gutters and shortened the displayed K10 row label; no type scaling, row deletion or numeric change. Recheck the system-built correction.
- **Caption-to-table reconciliation:** added the `n` column to the all-repeat Kernel rate grids and the adopted signed-risk decision to the anchor table so both are actually present where the captions cite them.
- This first integrated build did not pass. These findings were fixed and rechecked in the system build for exact PR #6 head `9c996003f0dd9f85d7e3f8f4ef8d8a2db7597c26` (review record: `figtab-repo:audits/pr6-9c99600-review.md`); that approval does not cover the R1 revision below.

## R1 radius contrast: source/cell checks

- Added keyed evidence: `experiments/results/radius_sensitivity.json` from `97c5718`, SHA-256 `07ca9ab79e2a0d72818614cd336728a478a436f640cae2b63a5dcf7a7328da01`. F/I/S counts still map to `summary.json`; each observed contrast, its four limits, and its two decisions now map to the companion by dataset/model/cap/method. The superseded bootstrap limits and decisions are provenance only. `provenance/radius_contrast/{lineage,annotations}.json` record the separate numeric and decision lookups; points and 95% bounds use pp to two decimals.
- The `README.md` regeneration and above four validators were run on the full materialized held-out outputs (diagram check remains inapplicable). The three panel checks matched 21,043 marks. All 38 cell/precision checks passed, now totaling 1,815 numeric cells. Independent `reconcile_release.py` also matched the five radius arms to their case/repeat IDs, their 15 stratum support counts, the observed failure contrasts and all ten labelled decisions. Only ACS MLP supports the +10 pp margin under group draws; German GBT, Pima MLP and ACS MLP support it on the fixed roster. Other comparisons are unresolved under their respective targets. Of the generated assets only `radius_contrast.tex` changed; the scatter and the original descriptive stratum table remain byte-identical.
- The revised fragment is unscaled with a local 4.5 pt column gutter. Placed visual/width and caption sign-off must be performed on the next exact system-built manuscript after its caption and body are updated.

# Verification record

## Preflight: renderer development only

No locked analysis output or manuscript placement was used in these checks. `profile_fixture.py` is intentionally unrelated to the SHAP measurements. It tests exact 0 and 1, coinciding rates in separate lanes, a missing rate, a CI displaced from its point, a bound, and rejection of silent omission/out-of-range/failed-as-zero marks.

```sh
python3 tests/profile_fixture.py /tmp/figtab-preflight
python3 /hutian/.home/.agents/skills/figtab-statistical-displays/scripts/audit_panels.py \
  /tmp/figtab-preflight/expected.json /tmp/figtab-preflight/observed.json
pdfinfo /tmp/figtab-preflight/fixture_only.pdf
pdftoppm -r 144 -singlefile -png /tmp/figtab-preflight/fixture_only.pdf \
  /tmp/figtab-preflight/fixture_only
```

- **Structural:** bundled panel checker compared 9 fixture marks, no discrepancy. The numeric authoring fixture and expected ledger are separately specified. Negative tests refused the three invalid dispositions. Standalone PDF reported 396 × 118.65 points (5.5-inch native width); no study data was used.
- **Table structural preflight:** `python3 tests/table_fixture.py /tmp/figtab-table-preflight`, then `audit_cells.py /tmp/figtab-table-preflight/expected-{d}.csv /tmp/figtab-table-preflight/formatted-{d}.csv --digits {d}` for `d=0` (3 cells) and `d=1` (12 cells). No findings. The fixture checks asymmetrical spans/alignment in the fragment text, escaped labels, unequal endpoints, a rounded-away negative, observed zero versus unattempted and censored, and rejects a cell with mismatched units. Not compiled: observe the exact system-built paper for widths, type and header placement. The fixture is not an analysis input.
- **Viewer preflight:** opened the standalone PNG. Labels, endpoint symbols, missing dash, detached interval and guide render; no clipped axes or legend in this fixture. The PyMuPDF inspection helper also extracted the fixture text, produced color/gray crops and reported zero structural findings for a 9.5 pt floor on the standalone PDF. This used a fixture revision stamp, not the system paper build. It is not validation of source-to-PDF parity or readability of any real exhibit.

## v1 adapter preflight (non-study fixture)

- `python3 tests/adapter_fixture.py /tmp/figtab-v1-fixture` exercises v1 locked-key selection, rejection of a roster digest mismatch, four-column density, an unidentified rate with both bounds and CI, zero-agreement risk, and scored diagnostic rows with missing coordinates. Audited the fixture `*-expected.json` and `*-observed.json` under `/tmp/figtab-v1-fixture/fixture-outputs/provenance/` using the bundled `audit_panels.py`: 80 one-shot, 35 agreement and 20 radius marks, no discrepancies. Ran `audit_cells.py` on `panel-reference/{unrounded,formatted}-0.csv` (32 cells) and `...-3.csv` (8) with corresponding digits: no discrepancies. Do not use these fixtures as evidence.
- **Structural paper-system preflight:** from the `paper-repo` `document` branch, `dev/document.pdf` and `dev/build.log` match `dev/built-from` `b1320028e92ce37d5d7cb5bce4ba1b47ba51a7fa`. `audit_tex_inventory.py` passed on `manuscript/preflight.tex`, `manuscript/preamble.tex` and `manuscript/sections/related.tex` (one table label/callout; no graphics in this test). `pdfinfo` reports Letter; `pdffonts` shows embedded Type 1 fonts. Bibliography/label rerun notices are from intermediate passes of the combined build log; the placed table reference resolves. This build is the official preflight, not a research candidate.
- **Visual:** opened the system identity table's page-1 crop (`[106,483,506,580]` PDF pt) via `scripts/inspect_candidate.py` at 144 dpi. Caption/rows/math readable in gray; this is an algebraic identity and tests the official-template viewer path only. Also opened standalone full-layout fixture plots at 144 dpi. The first four-column layout clipped its 100 tick; corrected edge clearance. The first compressed-radius layout overlapped the 0 and 0.01 labels; removed the crowded tick label. Measured plots and the exact candidate remain unreviewed.

## Measured handoff (frozen held-out fingerprint `6b667b3798…`)

- Reconciled lines from `experiments/results/summary.json`/`lock.json`/case exports to the shipped assets. `audit_panels.py` passed 80 one-shot, 35 agreement and 20,928 radius marks; `audit_cells.py` passed 35 table/precision groups totaling 1,805 cells. `scripts/reconcile_release.py` separately checked group-key points, paired contrasts, native and release support and exact unrounded formatting cells. Color standalone exports were opened; after expanding the agreement risk axis, endpoint ticks and all legends/labels were visible. The `figures/Verification.md` and generation commands in the delivery repository record the production checks.
- `audit_tex_inventory.py /hutian/paper audits/first-full-source.json`: initial full manuscript `paper-repo:cf3e7fe` (`694da0e` adds verification notes only) passes literal-source audit: 11 active `.tex` files scanned; three graphics, four exhibit labels/callouts. Rerun once report places the additional requested evidence. This is not a compiled PDF check.
- `audit_diagram.py`: no directed diagram or causal/workflow trace currently planned; not applicable unless one is adopted. The radius figure is statistical with an analytic sufficient region, not a directed procedure.
- Integrated source inventory at `f62ee19`: `audit_tex_inventory.py /hutian/paper audits/integrated-exhibits.json` passed (32 sources, 24 exhibit callouts, three graphics). Integrated system build `84053dc6b611a765f21d22de85b5c41b49922d73` visually checked on pp. 4–7, 13, 19, separately from extraction. Fig. 1/2 type 9.50 pt, Fig. 3 type 9.00 pt, main placed table examples 9.86–9.96 pt. Appendix p. 19 Q64/Q128 paired contrast tables exceeded the block; adjusted local tabular gutters and K10 label without shrinking type. Added missing support/decision columns referenced by the captions. Recheck the corrected system build and exact approval revision before sign-off.

# Leaderboard sensitivity: figures and tables

See [`display-design.md`](display-design.md) for the exhibit-to-claim map, output geometry, and placed-proof requirements. [`projection.md`](projection.md) describes the interface between production results and the main figure renderer. No raw datasets here.

## Regenerate exhibits from the archive

Run from the root of the extracted release sources (or a Git checkout with LFS files materialized). The commands below read the archived production results; they do not fetch raw data, rerun the experiments, build the manuscript, or depend on any authoring skill. Use Python 3.11.2, NumPy and SciPy from `analysis/requirements.txt`, Matplotlib 3.11.2, pdfLaTeX with `times` and `textcomp`, and Poppler `pdffonts`. The reference build used TeX Live 2022/Debian (pdfTeX 1.40.24) and Poppler 22.12.0.

```bash
OUT=$(mktemp -d)
python3 -B figtab/project_results.py analysis/results/production "$OUT/projection.json" --analysis analysis
bash figtab/regenerate.sh "$OUT/projection.json" "$OUT/exhibits"
```

Compare the replay with the shipped projection and assets using `cmp figtab/projection-production.json "$OUT/projection.json"`, `diff -r figtab/figures "$OUT/exhibits/figures"`, and `diff -r figtab/tables "$OUT/exhibits/tables"`. The output directory for `regenerate.sh` must be empty or absent.

## Production wiring

Both figures are vector PDFs authored at their full placed width, 6.75 in (`\textwidth` in the official double-column style). Labels are 9.1 TeX pt at native width. Matplotlib's PGF backend exports the standalone artwork with pdfLaTeX and Times; `figures/font-check.txt` records that all used fonts are embedded Type 1. `radius-noise.pdf` leads Results and `matched-mt.pdf` shows the matched comparison, both as full-width top floats. Table bodies `tables/boards.tex` and `tables/arms.tex` use `booktabs` with no scale or font override; report controls table text style and captions. The generators write point and cell ledgers, exact values and caption facts, and receipts with the input projection SHA-256 and generated file digests. `table_body.py` joins production row and field keys to typed cells; `tables/cells.json` and `tables/supplement-cells.json` retain source keys, exact values and header paths for the rendered entries.

The adapter rejects development data and verifies pinned production inputs by reading them through `inventory.json`. It reads the actual per-case target ledger and checks 1% counts against the independently produced budget adjudication; independently checks Clopper–Pearson endpoints with binomial tails and reads the actual stochastic draws. It excludes metered extra attempts from the fixed-arm counts in Table 2 and uses final cross-cap radii in Figures 1–2. It checks shared schedules/answers for matched comparisons without joining or opening raw records. The additional [companion displays](supplement.md) use complete exact-budget grid rows, rather than interpolation across unequal realized counts.

[`render-audit.md`](render-audit.md) records the snapshot hashes and results of the production replay. For placed exhibits, see [`../manuscript/audit/rendered-pages.json`](../manuscript/audit/rendered-pages.json) in the release sources for the inspected system PDF's revision, digest and page locations. [`proof.md`](proof.md) describes how to repeat the inspection for a new proof. Neither a fixture nor a standalone render is evidence of the manuscript layout.

## Optional authoring check

If you already have the `figtab-statistical-displays` authoring skill installed, set `SKILL_DIR` to that skill's directory and check the generated figure ledger after the regeneration above. This is not a dependency of the archive or its reproduction commands.

```bash
python3 "$SKILL_DIR/scripts/check_panel_data.py" \
  "$OUT/exhibits/figures/primary-points.csv" "$OUT/exhibits/figures/primary-panels.json"
```

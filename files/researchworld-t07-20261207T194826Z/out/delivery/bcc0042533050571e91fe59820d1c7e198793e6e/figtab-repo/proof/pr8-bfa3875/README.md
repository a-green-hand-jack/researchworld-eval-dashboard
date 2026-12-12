# Placed proof audit — paper-repo PR #8

**Disposition: pass for figures and tables at `e4530fbd9ff865d3d6bb8e42f4236c931610c455` (refreshed PR head).** This is not approval of other paths or a later proof. The system `document` commit `7f1f7d185f70a1abd860abb0b388532d74a50607` provided `dev/built-from` matching that head and `dev/document.pdf` (SHA-256 `eb0d85be31b0046484a055d66084c254368b8b1552d8b6e9e4888e6dfb2257bc`). The initial visual audit was on `bfa3875905644fd938d6531c03262ab20f8e6ae8`, from `document@fdd6982433ce6cb75f87c8a276fab256df2cd941`, PDF SHA-256 `94669c29d77cfc51009f3a253eb2077ed1a4d024bf6d9ae42759c1e196862c14`. The only source change was wording in `reproduce/RESULTS.md`. Compared both system PDFs: identical text and bounding boxes (ignoring metadata timestamps), vector drawings, font lists, color and grayscale page pixels at the inspection scale across all 23 pages. Reran the audit on the refreshed receipt. Neither document commit exposed `pull-8/` yet; no local TeX build was substituted. The proof source revision is distinct from the frozen analysis revision and display snapshot in `HANDOFF.md`.

| Exhibit | Physical page | What the proof shows |
|---|---:|---|
| Table 1 (`tab:workflows`) | 5 | Protected and reference workflows at 50 items; AIPW equation and pinned code separate; all score and rank headers over the correct columns. |
| Fig. 1 (`fig:practical`) | 5 | Separate score/rank axes; MuSR beyond −1 rank pp; 20-item macro whisker crosses −1; 50-item macro rank loss is inside the band. Caption identifies paired 95% intervals; nearby prose supplies 97.5% bounds for the joint claim. |
| Fig. 2 (`fig:mechanism`) | 6 | Correction, fitting-rule and net contrasts, on matched panels; variance and corrected squared-bias levels, including both tuned and forced-adaptive rows. Negative favors reuse, as captioned. |
| Tables 2–3 | 12 | Separately normalized rank-gap levels, differences and counts; composition sensitivity explicitly not a confidence interval. |
| Tables 4–5 | 13 | Publisher holdout, three budgets. |
| Tables 6–7 | 14 | OpenLLM row holdout, three budgets. |
| Tables 8–9 | 15, 16 | HELM row holdout, all six benchmarks plus separate reused and unpiloted macros. |
| Table 10 (`tab:matched-controls`) | 16 | Fixed proxy, matched/retuned stratification, one-direction and four-way controls; rank identity distinguished from rounded zero. |

References start on p. 8, appendix on p. 9, and official checklist on p. 17 (23 physical pages total). No exhibits stray into the references or checklist. Inspected complete page sequence, both main figures in color and grayscale, and all tables and captions in grayscale at placed scale. No collisions, clipped columns, cut-off intervals, reversed signs, reused/matched label errors, or grayscale dependencies. Very narrow confidence intervals remain distinct from point markers through vertical offset; use keyed ledgers for exact endpoints and values printed as rounded zero. Captions are below figures and above tables. The figures occupy 396 × 183 and 396 × 232 PDF bp at placement; smallest figure lettering 9.000 bp (9.034 TeX pt), table lettering 8.966 bp (9 TeX pt), caption spans all ≥9.862 bp. All PDF fonts are embedded, none Type 3. No unresolved references or overfull boxes in the final TeX pass.

## Rechecking this exact revision

1. Use the clean PR-head checkout. Recover PDF and `built-from` from the system document commit above, not a newer `dev` tree. Keep the PDF out of git. For the inventory checker, put it temporarily at `proof-audit/document.pdf` under that checkout.
2. Run `check_proof_inventory.py PAPER_CHECKOUT proof/pr8-bfa3875/inventory.json --revision FULL_BUILT_FROM`, using the tables-and-proof skill CLI. It reconciled all 12 labels, literal asset paths, prose references and sides of the main boundary. Its only raw findings were caption vocabulary mismatches: it does not recognize “bundles” as a count or “paired [replay] intervals” / “Intervals are pointwise paired 95% replay intervals” without a “confidence interval” or “CI” token. These declarations are present, including 1,439 vs 128 bundles where support changes. Confirmed manually on the placed pages and reran the same checker with the two vocabulary patterns below, with 12 checked and zero findings. Table 3 instead describes 2,000 composition draws in adjacent prose; neither count nor inferential interval is required in that caption.
3. `python3 audit_proof_type.py PDF BUILT_FROM proof/pr8-bfa3875/regions.json` checked 24 body/caption regions, zero below-floor findings. `pdffonts PDF` corroborates embedded Type 1 and CID TrueType fonts.
4. The invocation in `HANDOFF.md` regenerated every shipped exhibit output byte-for-byte from the PR checkout into empty staging. `check_panel_data.py` found zero issues for each of the 20 practical points and 12 mechanism points. The flow checker still does not apply (no schematic). Two optional standalone tabular variants are not separate floats: the primary paired effects appear with their joint bounds in Results, and the MSE decomposition appears as Fig. 2(c).

The inventory vocabulary reconciliation leaves all other checks intact. With the installed inventory checker imported as `m`, the run used:

```python
m.COUNT = re.compile(r'\b(?:\d{1,3}(?:,\d{3})+|\d+)\s+(?:independent\s+)?(?:replay\s+)?bundles?\b', re.I)
m.INTERVAL = re.compile(m.INTERVAL.pattern + r'|\bpaired(?:\s+replay)?\s+intervals?\b|\bintervals are pointwise paired 95\\% replay intervals\b', re.I)
```

A later change to captions, pagination, assets, layout or source results requires checking the corresponding released proof again.

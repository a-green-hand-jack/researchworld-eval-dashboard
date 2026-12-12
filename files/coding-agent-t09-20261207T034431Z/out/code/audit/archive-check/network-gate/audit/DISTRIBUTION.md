# Distribution and replay verification

Reference PDF SHA-256: `b8b1d5faf7647458095daab1244195b3d4ae3fdca3cbf03aa04294c33735347f`.

The analysis-only route ran in a separate fresh staging tree, starting from `/`, with the archived result CSVs, locked plan, the supplied scripts and source, and the three archived outcome-free diagnostic files. No external graph was in that staging tree. It freshly generated all derived displays, ran an independent numerical audit, and regenerated the PDF byte-for-byte under the declared Python and TeX environment. `recipient-rebuild.log` records the build. Full simulation and outcome-free graph calculations were replayed separately, from a copied source tree and copied pinned graph. All seven scientific trial CSVs and the three outcome-free diagnostics were byte-identical. Resource use is captured anew per rerun and is not included in byte parity for the full-run receipt/PDF.

The archive intentionally excludes the original publicly downloadable graph, source-paper PDFs, environment directory, and LaTeX build caches. No input to the analysis-only path is omitted. The handoff reference for page and exhibit placement is `gates/proof.json`. The integrity manifest covers all curated artifacts; `SHA256SUMS` is not self-listed.

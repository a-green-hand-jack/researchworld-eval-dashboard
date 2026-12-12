# Manuscript verification record

All proofs below are system builds using the command and declared output in `.forgejo/document.json`. `venue/neurips_2026.sty` is the unchanged official template. No PDF built in the working checkout is part of the evidence.

## Provenance and method checks

From the repository root, with `$SKILLS` set to the writing-skill directories' parent:

```sh
stage=$(mktemp -d)
python3 audit/export_claims.py --out "$stage"
python3 "$SKILLS/write-claim-evidence/scripts/check_claim_numbers.py" \
  --rows "$stage/result_rows.json" --claims "$stage/claims.json" \
  --tex manuscript/abstract.tex --tex manuscript/protocol.tex --tex manuscript/results.tex \
  --tex manuscript/scope-results.tex --tex manuscript/scope-appendix.tex
python3 audit/export_methods.py --out "$stage/executed_methods.json"
python3 "$SKILLS/write-method-fidelity/scripts/check_method_manifest.py" \
  --executed "$stage/executed_methods.json" --ledger audit/documented_methods.json
```

The claim script verifies the literal values against manifest-bound summaries. The method checker passed 14 matched fields (seven groups on each board); it compares settings extracted from the result summaries and fixed operators to the independently transcribed manuscript ledger. The source-to-text confirmations were obtained from the analysis owner in experiment-repo #7 (primary and uniform) and #9 (scope, uncertainty, and exploratory full-breadth diagnostic); the text incorporates the distinctions they identified. See [analysis replay](../analysis/README.md), [scope evidence](../analysis/SCOPE.md), and the [primary](../exhibits/PRIMARY-DISPLAYS.md) and [scope](../exhibits/SCOPE-DISPLAYS.md) display reconciliation. Claims stated in words, cohort meanings, and mathematical arguments require human reading in addition to numeric parity.

## Physical proof check

With matching manuscript sources checked out and the exact workflow PDF captured (consult its sibling `built-from`), use:

```sh
paper=/path/to/workflow/document.pdf
flags=$(python3 audit/inspect_pdf.py "$paper" --out "$stage/rendered_pages.json")
python3 "$SKILLS/write-manuscript-architecture/scripts/audit_manuscript_layout.py" \
  --layout "$stage/rendered_pages.json" $flags
pdffonts "$paper"
pdfinfo "$paper"
```

`inspect_pdf.py` requires PyMuPDF; it binds the literal exhibit labels to the physical caption pages, checks PDF link actions and internal destinations, and records the external URL inventory and PDF SHA-256. The URL check rejects relative URIs without following links; it does not establish that an external page is live or that the destination is still relevant. Inspect legibility separately. The workflow-built primary proof from `a9048aeae07ac2588ee7e87bf57221c1d1f523d1` passed the physical layout check at eight content pages. Its references began on p. 9, figures 1–2 and tables 1–2 placed legibly on pp. 5–7, and the appendix and all 16 checklist items followed. This proof predates placement of the later scope tables. The first fully integrated PDF at `1dbc109e33c4e893f454b1ed7b5326be7d258129` built but had over-width controls and overlap tables; this went back to the presentation owner for correction. Release proof must be checked on the approved version, not either intermediate proof.

The first complete, width-corrected proof, `7103374d9376448dc1601b1c23f31cfebba24e37`, passed the layout audit (SHA-256 `e9fd0591421dd1d9ef432b499bc049f1abc514b1f6b7b101f5074b0696c524e5`). It is a 27-page US Letter PDF (322,439 bytes): body pp. 1–8, references p. 9, appendices pp. 10–20, checklist pp. 21–27. All 26 exhibits were located and the wide tables were inspected at their placed size. The last LaTeX pass had no overfull boxes or unresolved citations or references. Fonts are embedded Type 1 or TrueType. The independent review of the next proof identified an obsolete relative URI in the official checklist; its visible text is preserved without a hyperlink in the revision. The abstract is one paragraph, 159 words. The recipient-copy analysis replay is separately recorded in [analysis/REPLAY.md](../analysis/REPLAY.md): 132 matching planned result files and three matching exploratory diagnostic files. Recheck the exact candidate build after any source revision.

The independently approved first release (`e935e2c79d75f23cac909f4cfc457f506ed11c9e`, PDF SHA-256 `b9fce1417f8ae7d65c7089c550ab226288ca36cd601aac9d7c5a7b42d4ff6686`) passed the numeric, method, layout and link checks. The obsolete address remains visible on checklist p. 26 without a PDF link action. The final LaTeX pass was clean of overfull and unresolved diagnostics; the 27-page US Letter proof has eight content pages, 81 resolved internal links and 13 distinct absolute HTTPS URLs. The five standalone display commands in the root README regenerated all 31 PDF/TeX assets exactly from the materialized results. The final revision adds a fixed-breadth dose readout from the same archived `dose_brackets.parquet` rows that feed the worked-brackets table in the first release; `export_claims.py` now checks those cap endpoints alongside the breadth claims. No analysis rerun or changes to the display inputs are needed for that prose change.

The earlier citation-bearing smoke build at `ca3761b9b5f58c0c6a05699324c0898c415b0527` confirmed the offline workflow and bibliography against the official style (PDF SHA-256 `74c1f93f7a682d3d3cb31b86217d70a55bf65e014ca70085107eda858ad67cfb`). The later design-only proof eliminated its bitmap monospace font by using a scalable font without modifying the official style.

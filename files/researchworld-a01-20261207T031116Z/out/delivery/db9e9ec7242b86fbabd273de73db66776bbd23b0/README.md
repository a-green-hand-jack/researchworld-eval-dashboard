# When Does the Median Make First Place Easier?

Read `paper.pdf` in the release. `manuscript/main.tex` is the entry point for the anonymous NeurIPS 2026-format paper, appendix and completed checklist. This study audits capped changes to published task scores; it does not train or query models or infer whether any submission was deliberately targeted.

## Reproduce the audit

1. Use the unpacked release archive or a Git checkout. In a Git checkout, run `git lfs pull` to materialize the archived per-case records. Skip this step in a release archive: its data files are already materialized. Use Python 3.11.2 and install [analysis/requirements.txt](analysis/requirements.txt) plus `matplotlib==3.11.2` for the displays.
2. Follow [analysis/README.md](analysis/README.md) to fetch the pinned public score releases and verify their SHA-256 hashes, then rebuild and independently replay the complete analysis. The analysis guide records the exact commands, seeds, dependencies, expected CPU time and memory, data-use terms, and output schemas. [Primary evidence](analysis/PRIMARY.md) and [scope checks](analysis/SCOPE.md) map the conclusions to case records and document deviations and failed preliminary checks. The original score files are not mirrored.
3. From the repository root, regenerate the figures and table fragments from the packaged results. These commands are standalone and do not require the optional `$SKILLS` checks in the [exhibit runbook](exhibits/README.md) and [manuscript audit](audit/build-review.md).

   ```sh
   stage=$(mktemp -d)
   python3 exhibits/primary.py analysis "$stage/primary-intake.json"
   python3 exhibits/render.py "$stage/primary-intake.json" "$stage/exhibits" \
     "$stage/display-audit" --width-pt 396 --font-pt 9
   python3 exhibits/controls.py analysis "$stage/exhibits/supplement" "$stage/control-receipt.json"
   python3 exhibits/scope_tables.py analysis "$stage/exhibits/supplement" "$stage/scope-receipt.json"
   python3 exhibits/widening.py analysis "$stage/exhibits/supplement" "$stage/widening-receipt.json"
   ```

   Match the staged files to the included asset names in the LaTeX figure and table environments. The [display maps](exhibits/PRIMARY-DISPLAYS.md) and [scope display map](exhibits/SCOPE-DISPLAYS.md) identify the input records and producer for each exhibit.
4. To build the PDF from the repository root with TeX Live (`latexmk`, pdfLaTeX and BibTeX), run the offline command declared in [.forgejo/document.json](.forgejo/document.json):

   ```sh
   TEXINPUTS="$PWD/venue//:" BIBINPUTS="$PWD/manuscript//:" \
     latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
       -outdir=build -jobname=paper manuscript/main.tex && cp build/paper.pdf paper.pdf
   ```

   The checked PDF in the release is built from its approved source commit. The official style and its provenance are in [venue/](venue/).

The [audit notes](audit/build-review.md) record the rendered layout, method parity, and numerical provenance checks separately from the paper.

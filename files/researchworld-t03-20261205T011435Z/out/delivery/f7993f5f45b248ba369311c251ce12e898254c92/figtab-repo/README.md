# figtab-repo

ResearchWorld presentation role. [`DISPLAYS.md`](DISPLAYS.md) describes the evidence and manuscript interface. The final paper repository receives rendered assets and their generators under `figures/`.

`python3 -B -m unittest discover -s tools -v` tests the layout renderers and PDF type-size auditor (environment in `requirements-render.txt`). For a rendered asset use `tools/audit_print_type.py ASSET.pdf --placed-width-texpt WIDTH --min-texpt MIN`; for text already placed in the system document use `--page N --rect X0 Y0 X1 Y1` with the page's top-left origin. Use `--expect` for representative labels, and inspect the PDF visually as well.
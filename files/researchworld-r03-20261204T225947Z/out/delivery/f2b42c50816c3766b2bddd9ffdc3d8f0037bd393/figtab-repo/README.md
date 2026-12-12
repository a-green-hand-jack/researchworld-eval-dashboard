# figtab-repo

ResearchWorld role: figtab-repo. See [`display-plan.md`](display-plan.md) for the claim-to-display contract. Final result assets and renderer are in `presentation/` on `paper-repo` dev; this repo mirrors the generator and design/audit notes without duplicating the results. See [`presentation/displays.md`](presentation/displays.md) for per-display provenance and run instructions.

`presentation/style.py` renders native-width vector PDFs with selectable text. `presentation/audit_pdf.py` checks figure label sizes at a declared placement width (`--place-width-tex-pt`), or actual text in a built paper page region (`--page` and `--box-bp`, with a top-left PDF-point origin). Use `--expect` to verify that expected label strings are in the audited region. Pass the venue's actual content floor as `--min-tex-pt`; paper captions and content may have different rules. The script does not replace inspection for clipping, contrast and line/label collisions.

`presentation/portability.py` draws controlled common-target curves and the locked paired row/blocked gains and interaction; `presentation/blocked_table.py` formats absolute and paired blocked results without reranking policies or recomputing inference.

`presentation/budget.py` draws operational MAE, a matched no-probe reference over the same changing residual targets, the one-sided upper band, and scoring-support retention. `presentation/build.py` joins the checked analysis exports by dataset, protocol, regime, policy and budget; it consumes threshold decisions rather than deriving them from the plotted values.

`presentation/gain.py` renders fitted and realized gain for the locked pooled-panel step and separates the signed alignment term from update cost. It scales normalized squared error by 10,000 for squared score points (not 100).

Run `python3 -m unittest discover -s tests -v` (checked with Matplotlib 3.11.2 and PyMuPDF 1.28.2). Tests use temporary unit-test fixtures; none are reported as data.
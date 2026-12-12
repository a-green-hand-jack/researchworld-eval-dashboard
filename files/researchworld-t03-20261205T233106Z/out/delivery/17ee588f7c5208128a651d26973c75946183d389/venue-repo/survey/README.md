# Survey of accepted papers (method)

`count_pdf_features.py` and `caption_pages.py` read the arXiv PDFs listed in `venue.md` (§7) with PyMuPDF.
Figures/tables of the main text = distinct `Figure N:`/`Table N:` captions on pages up to the page holding the
"References" heading; references = `\bibitem` entries of the arXiv LaTeX source's `.bbl` (cited works only);
abstract and introduction words from the extracted text. Counts were checked against the caption-page listing
by hand; they are approximate (±1 figure/table, ±10% words). Run: `python3 -I count_pdf_features.py` after
downloading the PDFs to `/tmp/surv/pdf/` (paths are hard-coded in the scripts).

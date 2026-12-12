# How the accepted-paper profile was made

Scripts (run in this order; PDFs and scratch go outside the repository):

1. `curl -s -o np2024.html https://proceedings.neurips.cc/paper_files/paper/2024` (list page, 4,034 main-track titles, retrieved 2026-12-05)
2. `python3 -I fetch_sample.py np2024.html PDF_DIR` downloads the 23 camera-ready PDFs listed by index in `sample_papers.json`.
3. `python3 -I profile_papers.py PDF_DIR profile_raw.csv` (PyMuPDF): main-text length, abstract and introduction words, figures and tables whose captions are in the main text, features.
4. `python3 -I bbl_counts.py PDF_DIR SCRATCH_DIR bbl_counts.json` (arXiv `\bibitem` counts) and `python3 -I refcounts.py PDF_DIR openalex_refs.json` (OpenAlex), fallbacks for the reference count.
5. `python3 -I summarize.py` writes `accepted_sample.csv` and `summary.json`.

Limits: a sample of 23, picked by title (not random) from the 2024 list; camera-ready papers had a 10-page main text, the 2026 submission limit is 9. Text extraction is regex-based: captions that do not start a line are missed, the abstract of one paper (index 2108) was not found, and references come from three sources (column `references_source`). Counts are for orientation, not exact. NeurIPS 2025 proceedings were not listed when this was fetched (the list page held 64 entries).

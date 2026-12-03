# venue-repo

Venue of the study: **NeurIPS 2026, Main Track** (reasons in `venue.md`).

- `venue.md`: what the venue requires (length, layout, type sizes and widths, anonymity, checklist, supplement, how reviewers judge), each with its source; what could not be established.
- `accepted-papers.md`: how accepted NeurIPS papers on this topic are written (abstract, introduction, figures, tables, references) and the budget derived for this paper.
- `data/`, `scripts/profile_sample.py`: the sample of 16 accepted papers and the script that measures it (`python3 -I scripts/profile_sample.py data/sample.json OUT_DIR`; needs PyMuPDF and curl).
- `template/`: the official NeurIPS 2026 kit as `ht-role venue neurips --template` copies it (`neurips_2026.sty`, `neurips_2026.tex`, `checklist.tex`), unchanged.
- `venue-library-neurips.md`: the world's venue-library record the requirements come from.
- `venue-artifacts.json`: the delivered paths the venue requires (names from `paper-repo`#3).

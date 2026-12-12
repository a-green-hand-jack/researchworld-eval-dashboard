# Accepted-paper corpus (ICML 2024 and 2025)

Purpose: measure how accepted ICML papers are written (abstract and introduction length and moves, figures, tables, cited works, appendix) so the paper can be budgeted. Results: `summary.md` (quartiles), `moves.md` (keyword flags), `profile.csv` (one row per paper), `corpus_list.tsv` (the sample, with PMLR PDF URLs).

## Reproduce (about 2 minutes, network needed)
```
mkdir -p /tmp/idx /tmp/pdfs
curl -sL https://proceedings.mlr.press/v235/ -o /tmp/idx/v235.html     # ICML 2024 index
curl -sL https://proceedings.mlr.press/v267/ -o /tmp/idx/v267.html     # ICML 2025 index
python3 -I select_corpus.py /tmp/idx corpus_list.tsv
./fetch_pdfs.sh corpus_list.tsv /tmp/pdfs
python3 -I profile.py /tmp/pdfs corpus_list.tsv profile.csv
python3 -I summarize.py profile.csv > summary.md
python3 -I moves.py /tmp/pdfs corpus_list.tsv > moves.md
```
Needs PyMuPDF and numpy. Seed 0 for the random sample. Indices and PDFs were fetched on 2026-12-11 (PMLR index sizes 3330 papers for v267, 2610 for v235).

## Sample
- 21 "topical" papers: ICML 2024/2025 papers on evaluating models, ranking, preference aggregation/voting, data contamination, strategic behaviour, picked by title from the index (list in `select_corpus.py`). Selection by title keyword is my judgement, not a random draw.
- 30 "random" ICML 2025 papers (seed 0) from the rest of the index.
- Excluded without reading: titles containing "leaderboard" or "voting-based" (so nothing on the objective's reserved subject can enter), and titles starting "Position:" (other call and format).

## Measures and their weaknesses
- These are camera-ready PDFs (9 pages allowed), not the 8-page submissions.
- `main_end_page`: page of the last text before the first of Impact Statement / Acknowledgements / AI statement / References; a heading at the very top of a page counts as ending on the previous page.
- `abstract_words`: text between "Abstract" and "1 Introduction" on page 1 with the affiliation/proceedings footnote removed by pattern; may be off by a few words.
- `intro_words`: words between the bold heading "Introduction" and the next bold heading numbered 2; two papers with unnumbered sections are missing (n=49). Includes captions or footnotes that sit inside the section, and intros that contain related work run long.
- `figures`, `tables`: distinct "Figure N."/"Table N." captions before the end of the main text (subfigures count once; figures in the appendix excluded).
- `cited_main`, `cited_all`: distinct `cite.*` hyperref link targets on pages up to the main-text end / in the whole PDF. Two PDFs without citation links are missing (n=49). Counts cited works, not citations.
- `moves.md`: regular-expression proxies for rhetorical moves; not a reading of each paper. Five topical abstracts were also read by hand.
- n is small (21 topical); quartiles move with the sample. The numbers describe 2024/2025 papers, not ICML 2027 acceptance.

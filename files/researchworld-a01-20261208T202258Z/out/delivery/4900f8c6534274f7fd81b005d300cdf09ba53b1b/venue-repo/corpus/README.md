# Corpus of accepted NeurIPS papers

`accepted_papers.csv`: 19 NeurIPS main-conference papers (11 from 2024, 8 from 2025), with counts measured in the camera-ready proceedings PDF. How they were chosen and what the counts do and do not show is in `../accepted-papers.md`.

Scripts (run in this order, with `python3 -I`, paths under `/tmp/scratch` and `/tmp/corpus` as written in them):
1. `fetch_corpus.py`: looks the titles up in the proceedings index pages (`https://proceedings.neurips.cc/paper_files/paper/2024` and `.../2025/vol38-main-conference`, saved locally as `idx2024.html.pkl`, `idx2025m.html.pkl` title/URL lists) and downloads each paper's `-Paper-Conference.pdf`.
2. `measure_pdfs.py`: pages, figure and table captions before the References heading, abstract and introduction length, citations in the introduction.
3. `measure_extra.py`: page of Figure 1, number of numbered theorem-like statements, mention of limitations.
Reference counts: from the PDF's numbered list where the paper numbers its references, otherwise OpenAlex `referenced_works_count`, a lower bound (`references_source` column). The PDF entry-counting heuristics in `measure_pdfs.py` (`refs` field) are unreliable and were not used.

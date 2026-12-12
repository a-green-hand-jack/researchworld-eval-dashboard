"""Page of Figure 1, numbered theorem-like statements, and 'limitation' mentions for the corpus.
Run after fetch_corpus.py and measure_pdfs.py (they write /tmp/scratch/corpus.pkl and rows.json)."""
import pymupdf, json, re
rows = json.load(open('/tmp/scratch/rows.json'))
for r in rows:
    d = pymupdf.open(r['file'])
    pg = next((i + 1 for i, p in enumerate(d) if re.search(r'^\s*(Figure|Fig\.)\s*1\s*[:.]', p.get_text(), re.M)), None)
    mt = '\n'.join(p.get_text() for p in d[:r['main_pages']])
    th = len(re.findall(r'^\s*(Theorem|Proposition|Lemma|Corollary)\s*\d+', mt, re.M))
    print(pg, th, 'limitation' in mt.lower(), r['title'][:50])

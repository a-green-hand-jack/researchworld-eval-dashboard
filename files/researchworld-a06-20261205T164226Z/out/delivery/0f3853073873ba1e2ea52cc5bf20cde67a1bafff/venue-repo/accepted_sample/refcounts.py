"""Reference counts of the sampled papers from OpenAlex (referenced_works_count), matched by exact title.
usage: python3 -I refcounts.py PDF_DIR OUT_JSON"""
import json, sys, os, time, urllib.parse, urllib.request, re
meta = json.load(open(os.path.join(sys.argv[1], 'meta.json')))
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
out = {}
for m in meta:
    u = 'https://api.openalex.org/works?filter=title.search:' + urllib.parse.quote(m['title'].replace(',', ' ').replace(':', ' ')) + '&per-page=10&select=title,referenced_works_count,publication_year,id'
    for a in range(3):
        try: d = json.load(urllib.request.urlopen(u, timeout=60)); break
        except Exception as e: d = {'results': []}; time.sleep(3)
    hits = [r for r in d['results'] if norm(r['title'] or '') == norm(m['title'])]
    out[m['index']] = {'openalex_refs': [h['referenced_works_count'] for h in hits], 'ids': [h['id'] for h in hits]}
    time.sleep(0.5)
json.dump(out, open(sys.argv[2], 'w'), indent=1)
for k, v in out.items(): print(k, v['openalex_refs'])

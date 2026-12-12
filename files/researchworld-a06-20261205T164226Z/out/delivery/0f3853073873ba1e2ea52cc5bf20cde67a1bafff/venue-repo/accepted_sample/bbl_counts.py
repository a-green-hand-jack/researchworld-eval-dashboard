"""Reference counts from the arXiv LaTeX source (.bbl \\bibitem count) of each sampled paper, matched by exact title.
usage: python3 -I bbl_counts.py PDF_DIR WORK_DIR OUT_JSON   (WORK_DIR: empty scratch directory for downloads)"""
import json, sys, os, re, time, tarfile, gzip, io, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
meta = json.load(open(os.path.join(sys.argv[1], 'meta.json'))); work = sys.argv[2]; os.makedirs(work, exist_ok=True)
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
ns = {'a': 'http://www.w3.org/2005/Atom'}
out = {}
def get(u):
    for a in range(4):
        try: return urllib.request.urlopen(u, timeout=90).read()
        except Exception as e: time.sleep(5)
    return None
for m in meta:
    q = 'ti:"%s"' % re.sub(r'[^A-Za-z0-9 ]', ' ', m['title'])
    x = get('https://export.arxiv.org/api/query?search_query=' + urllib.parse.quote(q) + '&max_results=5'); time.sleep(3.5)
    aid = None
    if x:
        for e in ET.fromstring(x).findall('a:entry', ns):
            if norm(e.find('a:title', ns).text) == norm(m['title']):
                aid = e.find('a:id', ns).text.rsplit('/abs/', 1)[1]; break
    rec = {'arxiv': aid, 'bibitems': None}
    if aid:
        b = get('https://arxiv.org/e-print/' + aid); time.sleep(3.5)
        if b:
            try:
                data = gzip.decompress(b)
            except Exception: data = b
            try:
                tf = tarfile.open(fileobj=io.BytesIO(data)); n = 0; found = False
                for mem in tf.getmembers():
                    if mem.name.endswith('.bbl'):
                        n += len(re.findall(r'\\bibitem', tf.extractfile(mem).read().decode('utf8', 'ignore'))); found = True
                if found: rec['bibitems'] = n
            except Exception as e: rec['err'] = str(e)
    out[m['index']] = rec; print(m['index'], rec, flush=True)
json.dump(out, open(sys.argv[3], 'w'), indent=1)

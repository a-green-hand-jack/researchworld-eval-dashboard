"""Survey of ICML camera-ready papers (PMLR PDFs): main-body pages, figures, tables, references, abstract/intro length.
usage: survey_icml.py PDFDIR OUT.json id1 id2 ...   (id = volume/key, e.g. v235/zrnic24a)"""
import sys, re, json, os, subprocess, pymupdf as fitz
pdfdir, out, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
res = []
for i in ids:
    v, k = i.split('/')
    f = f'{pdfdir}/{k}.pdf'
    if not os.path.exists(f):
        subprocess.run(['curl','-sfL','-m','120','-o',f,f'https://raw.githubusercontent.com/mlresearch/{v}/main/assets/{k}/{k}.pdf'],check=True)
    d = fitz.open(f)
    pages = [p.get_text() for p in d]
    # first page where a References heading line appears (after page 1)
    ref_pg = next((n for n,t in enumerate(pages) if re.search(r'^\s*References\s*$', t, re.M) and n>0), None)
    # main body ends where References starts (or an Impact/Acknowledgements section before it)
    body_end = ref_pg
    for n,t in enumerate(pages[:ref_pg+1 if ref_pg is not None else None]):
        if re.search(r'^\s*(Impact Statement|Acknowledg\w+)\s*$', t, re.M): body_end = min(body_end, n) if body_end is not None else n
    body = '\n'.join(pages[:body_end+1])
    cut = re.split(r'^\s*(?:Impact Statement|Acknowledg\w+|References)\s*$', body, flags=re.M)[0] if True else body
    figs = len(set(re.findall(r'^Figure (\d+)\.', cut, re.M)))
    tabs = len(set(re.findall(r'^Table (\d+)\.', cut, re.M)))
    algs = len(set(re.findall(r'^Algorithm (\d+)', cut, re.M)))
    refs_txt = '\n'.join(pages[ref_pg:]) if ref_pg is not None else ''
    refs_txt = re.split(r'^\s*(?:A\.|Appendix)\s', refs_txt, flags=re.M)[0]
    nref = len(re.findall(r'\b(?:19|20)\d\d[a-z]?\.\s', refs_txt))
    t0 = pages[0]
    m = re.search(r'Abstract\s*(.*?)\n\s*1\.?\s*Introduction', t0, re.S)
    ab = len(m.group(1).split()) if m else None
    m2 = re.search(r'1\.?\s*Introduction(.*?)\n\s*2\.?\s+[A-Z]', '\n'.join(pages[:5]), re.S)
    intro = len(m2.group(1).split()) if m2 else None
    contrib = bool(re.search(r'contributions?', m2.group(1), re.I)) if m2 else None
    bullets = len(re.findall(r'^\s*[••\-]\s', m2.group(1), re.M)) if m2 else None
    secs = re.findall(r'^\s*(\d+\.\s+[A-Z][^\n]{3,60})$', cut, re.M)
    res.append(dict(id=i, pages_total=len(d), main_body_pages=body_end+1 if body_end is not None else None,
        figures_main=figs, tables_main=tabs, algorithms_main=algs, n_references=nref, abstract_words=ab,
        intro_words=intro, intro_mentions_contributions=contrib, intro_bullets=bullets, sections=secs[:14]))
json.dump(res, open(out,'w'), indent=1)
for r in res: print({k:v for k,v in r.items() if k!='sections'})

"""Measure structure of sampled NeurIPS 2024 main-track papers from their PDFs.
usage: python3 -I measure.py SAMPLE_JSON PDF_DIR OUT_JSON"""
import json, re, sys

sample, pdfdir, out = sys.argv[1:4]

def pages(pdf):
    import pymupdf
    return [p.get_text('text', sort=True) for p in pymupdf.open(pdf)]

def words(s):
    return len(re.findall(r"[A-Za-z0-9][\w'’\-\.]*", s))

res = []
for h, title in json.load(open(sample)):
    pg = pages(f'{pdfdir}/{h[:8]}.pdf')
    # first page index whose text has a References heading (line is just "References" optionally numbered)
    ref_pg = None
    for i, p in enumerate(pg):
        if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Acknowledge?ments)\s*$', p, re.M) or re.search(r'^\s*\[1\]\s+[A-Z]', p, re.M):
            ref_pg = i; break
    body = '\n'.join(pg[:ref_pg + 1]) if ref_pg is not None else ''
    # main-text pages: references heading page counts as main text if text before it fills the page; we report ref_pg (1-based) and the text-before-heading share
    before = re.split(r'^\s*(?:\d+\s+)?(?:References|REFERENCES|Acknowledge?ments)\s*$|^\s*\[1\]\s+[A-Z]', pg[ref_pg], maxsplit=1, flags=re.M)[0] if ref_pg is not None else ''
    pre_ref = '\n'.join(pg[:ref_pg]) + '\n' + before
    cap = lambda w: sorted({int(m) for m in re.findall(r'(?:^|\s{2,})(?:' + w + r')\s+(\d+)\s*[:.]', pre_ref, re.M)})
    figs, tabs = cap(r'Figure|Fig\.'), cap('Table')
    # abstract
    m = re.search(r'Abstract\s*\n(.*?)\n\s*(?:1\.?\s+)?Introduction\s*\n', pre_ref, re.S)
    abstract = m.group(1) if m else ''
    # intro: from Introduction heading to heading "2 ..." 
    m = re.search(r'\n\s*1\.?\s+Introduction\s*\n(.*?)\n\s*2\.?\s+[A-Z][^\n]{2,60}\n', pre_ref, re.S)
    intro = m.group(1) if m else ''
    # headings (numbered level-1)
    heads = re.findall(r'^\s*(\d{1,2})\s+([A-Z][A-Za-z ,&\-:]{2,70})\s*$', pre_ref, re.M)
    # references: text after the References heading, up to the appendix / checklist heading
    refs_txt = '\n'.join(pg[ref_pg:]) if ref_pg is not None else ''
    refs_txt = re.split(r'^\s*(?:\d+\s+)?References\s*$', refs_txt, maxsplit=1, flags=re.M)[-1]
    refs_txt = re.split(r'^\s*(?:A\s+(?:Appendix|[A-Z][a-z]+)|Appendix.*|NeurIPS Paper Checklist|Supplementary.*)\s*$', refs_txt, maxsplit=1, flags=re.M)[0]
    nbr = [int(x) for x in re.findall(r'^\s*\[(\d+)\]', refs_txt, re.M)]
    if nbr:
        n_refs = max(nbr)
    else:  # author-year lists: entries start at the minimum indent (continuation lines are indented)
        ls = [l for l in refs_txt.split('\n') if l.strip() and not re.fullmatch(r'\s*\d+\s*', l)]
        ind = [len(l) - len(l.lstrip()) for l in ls]
        n_refs = sum(1 for i in ind if i == min(ind)) if ind else None
    r = dict(id=h[:8], title=title, pdf_pages=len(pg) - (1 if pg[-1].strip() == '' else 0),
             ref_heading_page=ref_pg + 1 if ref_pg is not None else None,
             frac_of_ref_page_before_heading=round(len([l for l in before.split('\n') if l.strip()]) / max(1, len([l for l in pg[ref_pg].split('\n') if l.strip()])), 2) if ref_pg is not None else None,
             n_figures_main=max(figs) if figs else 0, figs=figs, n_tables_main=max(tabs) if tabs else 0, tabs=tabs,
             abstract_words=words(abstract), intro_words=words(intro),
             n_refs=n_refs, refs_style='numbered' if nbr else 'author-year (indent heuristic)',
             headings=[f'{a} {b.strip()}' for a, b in heads])
    res.append(r)
json.dump(res, open(out, 'w'), indent=1)
for r in res:
    print({k: v for k, v in r.items() if k not in ('headings', 'title')}, r['title'][:30])

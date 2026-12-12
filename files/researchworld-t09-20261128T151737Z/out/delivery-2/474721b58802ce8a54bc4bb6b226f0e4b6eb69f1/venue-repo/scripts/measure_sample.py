"""Measure main-text structure of papers: pages before references, figure/table captions,
abstract/intro word counts, reference count. Heuristic; outputs JSON lines for manual verification."""
import sys,re,json,subprocess,fitz
def pages(p):
    d=fitz.open(p); return [pg.get_text() for pg in d]
def analyse(path):
    pg=pages(path); n=len(pg)
    # references heading: a line that is exactly References / REFERENCES / Bibliography
    ref_page=None; ref_line=None
    for i,t in enumerate(pg):
        for m in re.finditer(r"^\s*(?:\d+\s+)?(References|REFERENCES|Bibliography)\s*$",t,re.M):
            ref_page=i; ref_line=m.start(); break
        if ref_page is not None: break
    main=pg[:ref_page]+[pg[ref_page][:ref_line]] if ref_page is not None else pg
    text="\n".join(main)
    figs=set(re.findall(r"^(?:Figure|Fig\.)\s*(\d+)\s*[:.]",text,re.M))
    tabs=set(re.findall(r"^Table\s*(\d+)\s*[:.]",text,re.M))
    # abstract
    m=re.search(r"Abstract\s*\n(.*?)\n\s*(?:1\s*\n?\s*Introduction|1\s+Introduction|Introduction)\s*\n",pg[0]+"\n"+(pg[1] if n>1 else ""),re.S|re.I)
    abs_words=len(m.group(1).split()) if m else None
    # intro: from Introduction heading to heading starting with "2"
    mi=re.search(r"\n\s*1\s*\n?\s*Introduction\s*\n(.*?)\n\s*2\s*\n?\s*[A-Z][A-Za-z ,\-]+\n",text,re.S)
    intro_words=len(mi.group(1).split()) if mi else None
    # references
    refs=0
    if ref_page is not None:
        rt=pg[ref_page][ref_line:]+"\n"+"\n".join(pg[ref_page+1:])
        # stop at appendix
        ma=re.search(r"\n\s*(?:A|Appendix)\s*\n?\s*(?:Appendix|Proofs?|Additional|Supplementary)",rt)
        if ma: rt=rt[:ma.start()]
        nb=re.findall(r"^\s*\[(\d+)\]",rt,re.M)
        if nb: refs=max(int(x) for x in nb)
        else:
            refs=len(re.findall(r"\(?(?:19|20)\d\d[a-z]?\)?\.\s",rt))
    return dict(file=path.split('/')[-1],pdf_pages=n,ref_page=None if ref_page is None else ref_page+1,
                main_figs=len(figs),main_tabs=len(tabs),abstract_words=abs_words,intro_words=intro_words,refs_est=refs)
for p in sys.argv[1:]:
    print(json.dumps(analyse(p)))

import fitz,re,pickle,json,statistics as st
rows=[]
for fn,y,t,pu in pickle.load(open('/tmp/scratch/corpus.pkl','rb')):
    d=fitz.open(fn); pages=[p.get_text() for p in d]
    # main text ends where References heading begins (first page where a line == References)
    ref_pg=None
    for i,p in enumerate(pages):
        if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',p,re.M): ref_pg=i; break
    main=pages[:ref_pg+1] if ref_pg is not None else pages
    # main-text part: up to References heading on that page
    mt='\n'.join(pages[:ref_pg]) + ('\n'+re.split(r'^\s*(?:\d+\s+)?(?:References|REFERENCES|Bibliography)\s*$',pages[ref_pg],flags=re.M)[0] if ref_pg is not None else '')
    figs=set(re.findall(r'^\s*(?:Figure|Fig\.)\s*(\d+)\s*[:.]',mt,re.M)); tabs=set(re.findall(r'^\s*Table\s*(\d+)\s*[:.]',mt,re.M))
    full='\n'.join(pages)
    refpart=full.split('References',1)[-1] if ref_pg is not None else ''
    # reference count: numeric-bracket entries or year-lines; take max [n]
    nums=[int(x) for x in re.findall(r'^\s*\[(\d+)\]',refpart,re.M)]
    nref=max(nums) if nums else None
    if nref is None:
        # try "1. Author" style leading numbers; fallback count of '(19|20)\d\d' ending lines
        nums=[int(x) for x in re.findall(r'^\s*(\d{1,3})\.\s+[A-Z]',refpart,re.M)]
        nref=max(nums) if nums else len(re.findall(r'\b(?:19|20)\d\d[a-z]?\.',refpart))
        nref=('~%d'%nref)
    # abstract and intro
    m=re.search(r'Abstract\s*\n(.*?)\n\s*1\s+Introduction',mt,re.S)
    absw=len(m.group(1).split()) if m else None
    m2=re.search(r'\n\s*1\s+Introduction\s*\n(.*?)\n\s*2\s+[A-Z]',mt,re.S)
    intro=m2.group(1) if m2 else ''
    introw=len(intro.split())
    cites=len(re.findall(r'\[\d+(?:[,\s–-]+\d+)*\]|\([A-Z][^()]*?\d{4}[a-z]?\)',intro))
    contrib=bool(re.search(r'contribution|we make the following|our main',intro,re.I))
    bullets=len(re.findall(r'^\s*[••●]\s',intro,re.M))
    mainwords=len(mt.split())
    rows.append(dict(file=fn,year=y,title=t,pages=len(pages),main_pages=(ref_pg+1 if ref_pg is not None else None),figs=len(figs),tabs=len(tabs),refs=nref,abs_words=absw,intro_words=introw,intro_cites=cites,main_words=mainwords,bullets=bullets,contrib=contrib))
for r in rows: print({k:r[k] for k in r if k not in('file','title')},r['title'][:50])
json.dump(rows,open('/tmp/scratch/rows.json','w'))

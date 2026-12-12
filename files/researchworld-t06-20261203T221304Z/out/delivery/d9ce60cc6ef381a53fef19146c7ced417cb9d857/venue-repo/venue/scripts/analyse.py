import fitz,json,re,sys
meta=json.load(open('/hutian/w/survey/meta.json'))
rows=[]
for i,n in meta:
    d=fitz.open(f'/hutian/w/survey/pdf/{i}.pdf')
    pages=[p.get_text() for p in d]
    npg=len(pages)
    ref=None
    for k,t in enumerate(pages):
        if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',t,re.M): ref=k;break
    # last page of main text = ref page (refs may start mid page)
    main=pages[:ref+1] if ref is not None else pages
    # text before refs heading on ref page
    mt='\n'.join(pages[:ref]) + '\n' + re.split(r'^\s*(?:\d+\s+)?(?:References|REFERENCES|Bibliography)\s*$',pages[ref],flags=re.M)[0] if ref is not None else ''
    figs=set(re.findall(r'^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:.]',mt,re.M))
    tabs=set(re.findall(r'^\s*Table\s+(\d+)\s*[:.]',mt,re.M))
    ab=re.search(r'Abstract\s*(.*?)\n\s*1\s+Introduction',pages[0]+pages[1] if npg>1 else pages[0],re.S)
    abw=len(ab.group(1).split()) if ab else None
    # intro words
    im=re.search(r'\n\s*1\s+Introduction\s*\n(.*?)\n\s*2\s+[A-Z]',mt,re.S)
    iw=len(im.group(1).split()) if im else None
    rt=''
    if ref is not None:
        rt=re.split(r'^\s*(?:\d+\s+)?(?:References|REFERENCES|Bibliography)\s*$',pages[ref],flags=re.M)[-1]+'\n'.join(pages[ref+1:])
    nref=len(set(re.findall(r'^\s*\[(\d+)\]',rt,re.M)))
    if not nref: nref=len(re.findall(r'\b(?:19|20)\d\d[a-z]?\.\s',rt))
    # appendix start: find 'Appendix' / 'Checklist'
    app=[k for k,t in enumerate(pages) if k>(ref or 0) and re.search(r'^\s*(Appendix|A\s+[A-Z][a-z]+.*|Supplementary)',t,re.M)]
    cl=[k for k,t in enumerate(pages) if 'NeurIPS Paper Checklist' in t]
    rows.append(dict(id=i,title=n,pages=npg,ref_page=(ref+1 if ref is not None else None),figs=len(figs),tabs=len(tabs),abs_words=abw,intro_words=iw,refs=nref,checklist_page=(cl[0]+1 if cl else None),first_appendix_page=(app[0]+1 if app else None)))
for r in rows: print(r)
json.dump(rows,open('/hutian/w/survey/rows.json','w'),indent=1)

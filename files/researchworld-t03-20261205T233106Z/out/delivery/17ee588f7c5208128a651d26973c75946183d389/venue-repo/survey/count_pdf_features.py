import fitz, re, sys, glob, json
out=[]
for f in sorted(glob.glob('/tmp/surv/pdf/*.pdf')):
    doc=fitz.open(f)
    pages=[p.get_text() for p in doc]
    full="\n".join(pages)
    # references heading
    ref_page=None
    for i,t in enumerate(pages):
        if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',t,re.M):
            ref_page=i;break
    # body = text up to the references heading
    body=""
    for i,t in enumerate(pages):
        if ref_page is not None and i==ref_page:
            m=re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',t,re.M)
            body+=t[:m.start()];break
        body+=t
    figs=sorted(set(int(x) for x in re.findall(r'^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:.]',body,re.M)))
    tabs=sorted(set(int(x) for x in re.findall(r'^\s*Table\s+(\d+)\s*[:.]',body,re.M)))
    m=re.search(r'Abstract\s*(.*?)(?:\n\s*1\s+Introduction|\n\s*1\s*\n\s*Introduction|\n\s*Introduction)',full[:15000],re.S|re.I)
    abst=m.group(1) if m else ''
    # intro: from Introduction heading to next numbered section heading "2 "
    m2=re.search(r'(?:1\s+Introduction|\n\s*Introduction)\s*\n(.*?)\n\s*2\s+[A-Z][^\n]{3,60}\n',full,re.S)
    intro=m2.group(1) if m2 else ''
    # references count
    refs=0
    if ref_page is not None:
        rt="\n".join(pages[ref_page:])
        refs=len(re.findall(r'^\s*\[\d+\]',rt,re.M))
    print(f.split('/')[-1], 'pages',len(doc),'ref_page',None if ref_page is None else ref_page+1,
      'figs',figs[-1:] ,len(figs),'tabs',len(tabs),'abs_words',len(abst.split()),'intro_words',len(intro.split()),'bracketrefs',refs, 'bodywords',len(body.split()))

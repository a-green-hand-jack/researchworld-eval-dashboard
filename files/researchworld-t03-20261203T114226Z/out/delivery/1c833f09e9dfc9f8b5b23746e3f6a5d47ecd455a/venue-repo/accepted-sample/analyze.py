import pymupdf,json,re,statistics as st
S=json.load(open('/tmp/acc/sample.json'))
HD=re.compile(r'^\s*(References|REFERENCES|Bibliography)\s*$',re.M)
out=[]
for r in S:
    d=pymupdf.open('/tmp/acc/pdf/'+r['file'])
    pages=[p.get_text() for p in d]
    refp=next((i for i,t in enumerate(pages) if HD.search(t)),None)
    m=HD.search(pages[refp]); pre=pages[refp][:m.start()]
    # fraction of the reference page's height above the heading
    blocks=d[refp].get_text('blocks'); H=d[refp].rect.height
    y=[b[1] for b in blocks if HD.match(b[4].strip())]
    frac=(y[0]-72)/(H-144) if y else 0   # 1in margins, text block 9in
    frac=max(0,min(1,frac))
    main='\n'.join(pages[:refp])+'\n'+pre
    wa=len(r['abstract'].split()); sa=len(re.findall(r'[.!?](?:\s|$)',r['abstract']))
    im=re.search(r'\n\s*1\s*\n?\s*Introduction\s*\n(.*?)\n\s*2\s*\n?\s*[A-Z]',main,re.S)
    intro=im.group(1) if im else ''
    iw=len(intro.split()) if im else None
    ic=len(re.findall(r'\[\d+(?:[,\s–-]+\d+)*\]|\([A-Z][A-Za-z\-]+(?: et al\.)?,? \d{4}',intro)) if im else None
    contrib=bool(re.search(r'contributions?',intro,re.I)) if im else None
    figs=len(set(re.findall(r'^\s*Figure (\d+)\s*[:.]',main,re.M)))
    tabs=len(set(re.findall(r'^\s*Table (\d+)\s*[:.]',main,re.M)))
    # reference entries
    refpages=[]
    for i in range(refp,len(pages)):
        for b in d[i].get_text('blocks'):
            refpages.append((i,b[4].strip()))
    ents=[];started=False
    for i,t in refpages:
        if not started:
            if HD.match(t): started=True
            continue
        if re.match(r'^(A|B|C)?\s*(Appendix|Additional|Supplementary|NeurIPS Paper Checklist)',t) or re.match(r'^[A-C]\s*\n?\s*[A-Z][a-z]+',t) and len(t)<80: break
        if len(t)>40: ents.append(t)
    nref=len(ents)
    relw=bool(re.search(r'^\s*(\d+\s*\n?\s*)?Related Works?( and [A-Za-z ]+)?\s*$',main,re.M|re.I))
    lim=bool(re.search(r'^\s*(\d+(\.\d+)?\s*\n?\s*)?(Discussion and )?Limitations?( and [A-Za-z ]+)?\s*$',main,re.M|re.I)) or bool(re.search(r'^Limitations?[ .:]',main,re.M))
    nsec=len(re.findall(r'^\s*\d\s*\n[A-Z][A-Za-z ,&:\-]{3,60}\s*$',main,re.M))
    out.append(dict(title=r['title'],url='https://papers.nips.cc'+r['url'],main_pages=round(refp+frac,1),abstract_words=wa,abstract_sentences=sa,intro_words=iw,intro_cites=ic,intro_contrib=contrib,figs=figs,tabs=tabs,nref_blocks=nref,relwork_heading=relw,limit_heading=lim,total_pages=len(pages)))
for o in out: print({k:v for k,v in o.items() if k not in('url',)})
json.dump(out,open('/tmp/acc/metrics.json','w'),indent=1)
def s(k):
    v=[o[k] for o in out if o[k] is not None and not isinstance(o[k],bool)]
    return (len(v),min(v),st.median(v),max(v),round(st.mean(v),1))
for k in('main_pages','abstract_words','abstract_sentences','intro_words','intro_cites','figs','tabs','nref_blocks'): print(k,s(k))
print('relwork',sum(o['relwork_heading'] for o in out),'lim',sum(o['limit_heading'] for o in out),'contrib',sum(1 for o in out if o['intro_contrib']),sum(1 for o in out if o['intro_contrib'] is not None))

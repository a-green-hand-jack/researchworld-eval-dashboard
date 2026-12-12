import pymupdf,re,json,glob,os,statistics as st
meta=json.load(open('/tmp/work/meta.json'))
HEAD=re.compile(r'^\s*(\d+\s+)?References\s*$')
out=[]
for f in sorted(glob.glob('/tmp/work/pdf/*.pdf')):
    k=os.path.basename(f)[:8]; d=pymupdf.open(f)
    # locate References heading page + y fraction
    refp=refy=None
    for i,p in enumerate(d):
        for b in p.get_text('blocks'):
            if HEAD.match(b[4].strip().split('\n')[0]) and len(b[4].strip().split('\n'))<=2:
                refp,refy=i,b[1]/p.rect.height; break
        if refp is not None: break
    main_pages=refp+ (refy-0.1)/0.8 if refp is not None else None   # y in [~0.1,0.9] text block
    body="".join(d[i].get_text() for i in range(refp+1))
    body=body[:re.search(r'^\s*(\d+\s+)?References\s*$',body,re.M).start()]
    figs=sorted(set(int(x) for x in re.findall(r'^\s*Figure\s+(\d+)\s*:',body,re.M)))
    tabs=sorted(set(int(x) for x in re.findall(r'^\s*Table\s+(\d+)\s*:',body,re.M)))
    first="\n".join(d[i].get_text() for i in range(min(3,len(d))))
    a=re.search(r'Abstract\s*\n(.*?)\n\s*1\s*\n?\s*Introduction',first,re.S)
    abst=a.group(1) if a else ''
    intro=re.search(r'\n\s*1\s*\n?\s*Introduction\s*\n(.*?)\n\s*2\s*\n?\s+[A-Z]',body,re.S)
    introt=intro.group(1) if intro else ''
    refs_text="\n".join(d[i].get_text() for i in range(refp,len(d)))
    rs=re.search(r'^\s*(\d+\s+)?References\s*$',refs_text,re.M); refs_text=refs_text[rs.end():]
    cut=re.search(r'^\s*(A\s+|Appendix|NeurIPS Paper Checklist)',refs_text,re.M)
    nums=[int(x) for x in re.findall(r'^\s*\[(\d+)\]',refs_text,re.M)]
    if nums: nref=max(nums)
    else:
        nref=len(re.findall(r'(?:19|20)\d\d[a-z]?\.\s',refs_text[:cut.start()] if cut else refs_text))
    out.append(dict(id=k,title=meta[k][0],total_pages=len(d),ref_start_page=refp+1,main_pages=round(main_pages,1),figs=len(figs),tabs=len(tabs),abstract_words=len(abst.split()),abs_has_digit=bool(re.search(r'\d',abst)),intro_words=len(introt.split()),intro_mentions_contribution=bool(re.search(r'contribution',introt,re.I)),intro_bullets=bool(re.search(r'[•]|\n\s*\(\d\)|\n\s*\d\.\s',introt)),refs=nref,refs_numeric=bool(nums)))
for r in out: print(r)
json.dump(out,open('/tmp/work/stats2.json','w'),indent=1)
for key in ['main_pages','figs','tabs','abstract_words','intro_words','refs']:
    v=[r[key] for r in out if r[key]]
    print(key,'n',len(v),'min',min(v),'median',st.median(v),'max',max(v),'mean',round(st.mean(v),1))

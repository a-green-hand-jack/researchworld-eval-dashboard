import os
ROOT=os.environ['ROOT']

import pymupdf,re,sys,glob,os
out=[]
for f in sorted(glob.glob(ROOT+'/pdf/*.pdf')):
    name=os.path.basename(f)[:-4]
    d=pymupdf.open(f)
    pages=[p.get_text() for p in d]
    open(ROOT+f'/txt/{name}.txt','w').write('\n\n=====PAGE=====\n'.join(pages))
    # references start page: first page where a line is exactly References
    refp=None
    for i,t in enumerate(pages):
        if re.search(r'^\s*(\d+\s+)?(R\s*EFERENCES|References|REFERENCES|Bibliography)\s*$',t,re.M):
            refp=i;break
    # abstract
    full='\n'.join(pages)
    m=re.search(r'(?:^|\n)\s*(?:A\s*BSTRACT|Abstract)\s*\n(.*?)(?:\n\s*(?:1\s*\n?\s*)?(?:I\s*NTRODUCTION|Introduction)\b)',full,re.S)
    abs_w=len(m.group(1).split()) if m else None
    # figure/table captions in main text
    main=''.join(pages[:refp+1]) if refp is not None else full
    figs=set(re.findall(r'^\s*(?:Figure|Fig\.)\s*(\d+)\s*[:.]',main,re.M))
    tabs=set(re.findall(r'^\s*Table\s*(\d+)\s*[:.]',main,re.M))
    figs_all=set(re.findall(r'^\s*(?:Figure|Fig\.)\s*(\d+)\s*[:.]',full,re.M))
    tabs_all=set(re.findall(r'^\s*Table\s*(\d+)\s*[:.]',full,re.M))
    print(f'{name:10s} pages={len(d):3d} refstart_page={None if refp is None else refp+1} abs_words={abs_w} figs_main={len(figs)} tabs_main={len(tabs)} figs_all={len(figs_all)} tabs_all={len(tabs_all)}')

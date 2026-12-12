import pymupdf, re, glob
for f in sorted(glob.glob('/tmp/surv/pdf/*.pdf')):
    doc=pymupdf.open(f)
    pages=[p.get_text() for p in doc]
    heads=[i+1 for i,t in enumerate(pages) if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',t,re.M)]
    appx=[i+1 for i,t in enumerate(pages) if re.search(r'^\s*(Appendix|APPENDIX|A\s+[A-Z][a-z]+)',t,re.M)][:3]
    caps=[]
    for i,t in enumerate(pages):
        for m in re.finditer(r'^\s*(Figure|Fig\.|Table)\s+(\d+)\s*[:.]',t,re.M):
            caps.append((i+1,m.group(1)[0]+m.group(2)))
    print(f.split('/')[-1],'refheads',heads,'appx?',appx,'\n  caps',caps[:20])

import sys,re,pymupdf,glob
for f in sorted(glob.glob(sys.argv[1]+'/*.pdf')):
    d=pymupdf.open(f); print('==',f.split('/')[-1])
    for i,p in enumerate(d):
        t=p.get_text()
        for m in re.finditer(r'^(Figure|Fig\.|Table)\s+(\d+)\s*[:.]',t,re.M): print(' p',i+1,m.group(0).strip())
        for m in re.finditer(r'^\s*(\d+\s+)?(References|REFERENCES|Appendix|APPENDIX|A\s+Appendix|Acknowledg\w+|Checklist|NeurIPS Paper Checklist)\b.*$',t,re.M):
            print(' p',i+1,'HEAD:',m.group(0).strip()[:60])

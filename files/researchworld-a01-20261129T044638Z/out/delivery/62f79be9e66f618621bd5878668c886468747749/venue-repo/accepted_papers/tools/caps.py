import os
ROOT=os.environ['ROOT']

import re,sys
name=sys.argv[1]; refp=int(sys.argv[2])
pages=open(ROOT+f'/txt/{name}.txt').read().split('\n\n=====PAGE=====\n')
for i,t in enumerate(pages,1):
    caps=re.findall(r'^\s*((?:Figure|Fig\.|Table|FIGURE|TABLE)\s*\d+[^\n]{0,50})',t,re.M)
    if caps: print(i,'(main)' if i<=refp else '(after)',caps)

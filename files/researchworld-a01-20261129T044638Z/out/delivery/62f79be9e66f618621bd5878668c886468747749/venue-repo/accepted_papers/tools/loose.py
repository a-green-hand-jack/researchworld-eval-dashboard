import os
ROOT=os.environ['ROOT']

import re,glob,os
refp={'arena':9,'axioms':11,'elo':14,'mcq':10,'mirage':10,'mmlu':9,'oren':11,'recht':9,'rliable':11,'statrank':11,'tinybench':10}
for n,r in refp.items():
    pages=open(ROOT+f'/txt/{n}.txt').read().split('\n\n=====PAGE=====\n')
    F=set();T=set();Fa=set();Ta=set()
    for i,t in enumerate(pages,1):
        for k,x in re.findall(r'^\s*(Figure|Fig\.|Table|FIGURE|TABLE)\s*(\d+)\s*[:.]',t,re.M):
            s=T if k.lower().startswith('t') else F
            sa=Ta if k.lower().startswith('t') else Fa
            sa.add(x)
            if i<=r: s.add(x)
    print(n,'main figs',sorted(map(int,F)),'tabs',sorted(map(int,T)),'| total figs',len(Fa),'tabs',len(Ta))

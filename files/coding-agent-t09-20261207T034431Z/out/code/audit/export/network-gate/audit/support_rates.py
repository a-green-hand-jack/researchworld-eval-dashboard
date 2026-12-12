#!/usr/bin/env python3
"""Physical trial-rate adapter for the Table 2 support measures."""
import csv
import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
p=json.loads((root/'plan.json').read_text()); g=root/'audit/gates'
cells=[(r[0],d,k) for r in p['graphs'] for d in p['designs'] for k in ('zero_upper','both80')]
n=p['repeats']['main']; rev=p['revision']
cell=lambda a,b,c: '/'.join([a,b,c])
def ids(i,a,b,k,r):
    return dict(cell=cell(a,b,k),replicate=str(r),block=f'{a}/{r}',seed=f'{p["streams"]["main"]}:{i}:{r}')
expected=[ids(i,a,b,k,r) for i,(a,*_) in enumerate(p['graphs']) for _,b,k in [c for c in cells if c[0]==a] for r in range(n)]
(g/'support-plan.json').write_text(json.dumps(dict(revision=rev,min_blocks={cell(*c):n for c in cells},rows=expected))+'\n')
for name,path in [('support-rates.csv',Path(sys.argv[1])),('support-replay.csv',Path(sys.argv[2]))]:
    with (g/name).open('w',newline='') as fout:
        w=csv.DictWriter(fout,list(expected[0])+['revision','status','numerator','denominator','value','na_reason']); w.writeheader()
        for i,(a,*_) in enumerate(p['graphs']):
            with (path/(a+'.csv')).open() as f:
                for row in csv.DictReader(f):
                    if row['dgp']!='None' or row['method']!='DM': continue
                    for k,y in [('zero_upper',int(row['upper'])==0),('both80',int(row['low80'])>0 and int(row['high80'])>0)]:
                        w.writerow(dict(**ids(i,a,row['design'],k,int(row['rep'])), revision=rev,status='ok',numerator=int(y),denominator=1,value=int(y),na_reason=''))

"""Run the frozen, fixed-board analysis; deterministic CSV/JSON apart from the run log."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from math import ceil
import numpy as np
from boards import load, SCALE
from engine import Engine, cap, subsets, RULES, CAPS

SEED = 5163
DRAWS = 4096
RES=Path('results')


def write_csv(name, header, rows):
    with (RES/name).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n'); w.writerow(header); w.writerows(rows)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(); p.add_argument('--pilot',action='store_true',help='real inputs, primary cap on HELM only; no release artifacts'); args=p.parse_args()
    boards=load()
    if args.pilot:
        e=Engine(boards['helm'].scores); a,l=e.solve(cap(e.s,'a10')); z=subsets(6,2)
        print('Pilot checked serialization-free primary worker;', a.shape,l.shape,z.shape,e.hist)
        return
    RES.mkdir(exist_ok=True)
    cost=[]; random=[]; stats={}; diag={}
    for key,b in boards.items():
        x=b.scores; e=Engine(x); n,m=x.shape; k=ceil(m/4)
        order=np.lexsort((np.array(b.ids),-x.sum(1)))
        decile=np.zeros(n,dtype=bool); decile[order[:ceil(n/10)]]=True
        before=np.column_stack((x.sum(1),e.sorted[:,(m-1)//2],e.sorted[:,0],e.b))
        roster=[[b.ids[i] for i in np.flatnonzero(a==a.max())] for a in before.T]
        stats[key]={'n':n,'m':m,'k':k,'excluded':b.excluded,'flagged':b.flagged,'tasks':b.tasks,
                    'leader_ids':dict(zip(RULES,roster)), 'decile_n':int(decile.sum())}
        variants=[('full',e,mode,1) for mode in (CAPS if key in ('helm','open') else ('a10',))]
        if key in ('helm','open'):
            variants += [('cofirst',e,'a10',0)]
            variants += [('drop:'+task,Engine(np.delete(x,j,axis=1)),'a10',1) for j,task in enumerate(b.tasks)]
        # Each scenario is a fixed panel; per-target models are not independent samples.
        counts=Counter()
        for variant,eng,cm,strict in variants:
            y=cap(eng.s,cm)
            a,l=eng.solve(y,strict)
            if variant=='full' and cm=='a10' and key in ('helm','open'):
                if key=='open':
                    z=subsets(m,k)
                else:
                    rng=np.random.default_rng(SEED)
                    z=np.zeros((DRAWS,m),dtype=np.int64)
                    for row in z:
                        row[rng.choice(m,k,replace=False)]=1
                got=e.random_masks(y,z)
                assert (got<=np.sum(a<=k,axis=0)).all()
                random.extend((key,i,*[int(v) for v in row]) for i,row in enumerate(got))
            if variant=='full' and cm=='a10' and key=='open':
                for i,val in enumerate(e.conventional_median(y)):
                    cost.append((key,'midpoint',cm,b.ids[i],int(decile[i]),m,'median',val if val<=m else -1,-1))
            for i,uid in enumerate(b.ids):
                for j,r in enumerate(RULES):
                    val=a[i,j]
                    cost.append((key,variant,cm,uid,int(decile[i]),eng.m,r,int(val) if val<=eng.m else -1,int(l[i,j]) if j<3 else -1))
            if eng is not e:
                counts.update(eng.hist)
        counts.update(e.hist); diag[key]=dict(counts)
        print(key,n,m,'solver',dict(counts),flush=True)
    write_csv('costs.csv',['board','variant','cap','target','top_decile','tasks','rule','k','lift_atoms'],cost)
    write_csv('random.csv',['board','draw',*RULES],random)
    for name,data in [('boards.json',stats),('solver.json',diag)]:
        (RES/name).write_text(json.dumps(data,indent=2)+'\n')
    metrics={'seed':SEED,'draws_helm':DRAWS,'score_scale':SCALE,'primary_cap':'a10','strict':True,
             'rules':RULES,'caps':CAPS,'source_pin_sha256':digest(Path('data/sources.json')),
             'results_sha256':{n:digest(RES/n) for n in ['costs.csv','random.csv','boards.json','solver.json']}}
    (RES/'receipt.json').write_text(json.dumps(metrics,indent=2)+'\n')

if __name__=='__main__':
    main()

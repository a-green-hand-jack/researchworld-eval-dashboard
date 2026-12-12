"""Independent re-reduction of the primary contrast from unclipped atomic predictions.
Uses only Python's standard library; no imports from the scorer or report generator.
"""
import collections as c
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import fmean

P=Path('runs'); A=Path('audit')

def gz(name):
    with gzip.open(P/name,'rt',newline='') as f: return list(csv.DictReader(f))

def output(name,rows):
    with (A/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

def main():
    eligibility={}
    for r in gz('eligible.csv.gz'):
        if r['panel']=='mteb-natural' and r['core']=='True':
            key=tuple(r[k] for k in ('fold','row','rot')); assert key not in eligibility
            assert int(r['available'])>=24
            eligibility[key]=(r['model'],r['group'],int(r['targets']))
    atomic=c.defaultdict(dict)
    for r in gz('atomic.csv.gz'):
        key=tuple(r[k] for k in ('fold','row','rot'))
        if key not in eligibility: continue
        arm,rep,t=r['method'],int(r['draw']),r['task_idx']; y,p=float(r['truth']),float(r['pred'])
        assert 0<=y<=1 and math.isfinite(p)
        q=atomic[key,arm,rep]; assert t not in q
        q[t]=(y,p)
    assert set(atomic) == {(key,q,d) for key in eligibility for q,n in [('trace',1),('random',8)] for d in range(n)}
    vals=c.defaultdict(list); gr={}
    for key,(model,group,count) in eligibility.items():
        gr[model]=group; truth={t:y for t,(y,p) in atomic[key,'trace',0].items()}; assert len(truth)==count
        for q,n in [('trace',1),('random',8)]:
            loss=[]
            for d in range(n):
                xs=atomic[key,q,d]; assert {t:y for t,(y,p) in xs.items()}==truth
                loss.append(fmean(abs(y-min(1,max(0,p))) for y,p in xs.values()))
            vals[model,q].append(100*fmean(loss))
    modelids=sorted({r[0] for r in eligibility.values()}); bygroup=c.defaultdict(list)
    audit=[]
    for m in modelids:
        line={'model':m,**{q:fmean(vals[m,q]) for q in ('trace','random')}}; audit.append(line)
        bygroup[gr[m]].append(line)
    output('primary_model_scores.csv',audit)
    with open('results/paired.csv',newline='') as f:
        row,=[r for r in csv.DictReader(f) if (r['panel'],r['cohort'],r['k'],r['comparator'])==('mteb-natural','core','4','random')]
    d=[r['random']-r['trace'] for r in audit]; estimate=fmean(d)
    assert abs(float(row['delta'])-estimate)<1e-12
    assert int(row['wins'])==sum(x>1e-10 for x in d)
    assert int(row['losses'])==sum(x< -1e-10 for x in d)
    assert int(row['models'])==len(audit)==len(modelids) and int(row['groups'])==len(bygroup)
    specs=[dict(id='C1',csv='primary_model_scores.csv',key=['model'],expected_keys=[[m] for m in modelids],n=len(modelids),value='random',subtract='trace',op='mean',expected=float(row['delta']),atol=1e-12)]
    (A/'claims.json').write_text(json.dumps(specs,indent=2)+'\n')
    counts=[dict(stratum='mteb-natural-k4-core',block_id=g,method=q,status='ok',numerator=sum(r[q]<=5 for r in v),denominator=len(v)) for g,v in sorted(bygroup.items()) for q in ('trace','random')]
    output('endpoints.csv',counts)
    a={'mean_gap':estimate,'models':len(audit),'groups':len(bygroup),'model_rotations':len(eligibility),'atomic_rows':sum(map(len,atomic.values())),
       'task_outcomes':sum(r[-1] for r in eligibility.values()),'wins':int(row['wins']), 'losses':int(row['losses']),'trace_mean':fmean(r['trace'] for r in audit),'random_mean':fmean(r['random'] for r in audit)}
    (A/'independent.json').write_text(json.dumps(a,indent=2)+'\n'); print(json.dumps(a,indent=2))

if __name__=='__main__': main()

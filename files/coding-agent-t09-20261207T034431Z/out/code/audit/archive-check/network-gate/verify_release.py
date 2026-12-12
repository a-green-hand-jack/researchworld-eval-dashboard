#!/usr/bin/env python3
"""Independent numerical audit; does not import the simulator or reducer."""
import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from math import fsum, isclose, sqrt
from pathlib import Path
from statistics import stdev

from scipy.special import stdtrit


def csv_rows(path):
    with path.open() as f:
        yield from csv.DictReader(f)


def close(x,y):
    if not isclose(float(x),float(y),abs_tol=1e-10,rel_tol=1e-11):
        raise ValueError((x,y))


def ci(arr,n,alpha,root=False):
    m=fsum(arr)/n; w=stdtrit(n-1,1-alpha/2)*stdev(arr)/sqrt(n)
    return tuple(sqrt(max(0,x)) if root else x for x in (m,m-w,m+w))


def emit(path, rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0])); w.writeheader(); w.writerows(rows)


def audit(pl,raw,fig,dst):
    P=json.loads(pl.read_text()); n=P['repeats']['main']
    keys=('graph','design','dgp','method')
    summaries={tuple(x[k] for k in keys):x for x in csv_rows(fig/'summary.csv')}
    data={}; checks={}; comb=[]
    for name,*_ in P['graphs']:
        group=defaultdict(dict)
        for r in csv_rows(raw/f'{name}.csv'):
            key=tuple(r[k] for k in keys); trial=int(r['rep']); assert r['graph']==name and trial not in group[key]
            estimate, truth, projected, v1,v2 = (float(r[k]) for k in ('estimate','truth','noiseless','noise_i','noise_c'))
            error=estimate-truth; b2=(projected-truth)**2
            group[key][trial]=(error,b2,v1,v2,b2+v1+v2,int(r['upper']),int(r['low80']),int(r['high80']))
        for key,ordered in group.items():
            assert set(ordered)==set(range(n))
            seq=[ordered[r] for r in range(n)]
            e,b,v1,v2,ms,upper,l80,h80=map(list,zip(*seq)); row=summaries[key]
            assert int(row['n'])==n
            assert int(row['zero_upper'])==upper.count(0)
            assert int(row['both80'])==sum(l>0 and h>0 for l,h in zip(l80,h80))
            for id,arr,root in [('bias',e,False),('mae',list(map(abs,e)),False),('rmse',[x*x for x in e],True),
                                ('proj',b,True),('indiv',v1,True),('grouped',v2,True),('ideal',ms,True)]:
                vv=ci(arr,n,.05,root); checks[key+(id,)]=vv
                for suffix, value in zip(('', '_lo','_hi'),vv): close(row[id+suffix],value)
            data[key]=e
    expected={(g[0],d,f,m) for g in P['graphs'] for d in P['designs'] for f in P['dgps'] for m in P['methods']}
    assert set(summaries)==set(data)==expected
    primary=json.loads((fig/'primary.json').read_text())
    primary_lines=(fig/'primary.tex').read_text().splitlines()
    nv=[]; claims=[]; wrows=[]; wclaims=[]
    spec={
      'cubic_i':('S48-80 individual cubic','Cubic','Linear'),
      'cubic_c':('S48-80 cluster cubic','Cubic','Linear'),
      'threshold_design':('Stanford3 threshold','Cluster Linear','Individual Linear'),
      'radius':('Stanford3 cluster TwoHop','TwoHop','Linear'),
    }
    for j,(id,g,f,d1,m1,d2,m2) in enumerate(P['primary']):
        ea=data[g,d1,f,m1]; eb=data[g,d2,f,m2]; p=ci([abs(a)-abs(b) for a,b in zip(ea,eb)],n,.05/len(primary))
        for x,y in zip(primary[id]['interval'],p): close(x,y)
        aa,bb=fsum(map(abs,ea))/n,fsum(map(abs,eb))/n
        expected_line=f' & {aa:.3f} & {bb:.3f} & {p[0]:+.3f} & $[{p[1]:.3f}, {p[2]:.3f}]$'
        assert sum(expected_line in line for line in primary_lines)==1
        cohort,m,ref=spec[id]
        for typ,v in zip(('delta','lower','upper'),p):
            row=dict(result_id=id+'_'+typ,metric='MAE difference '+typ,method=m,reference=ref,cohort=cohort,unit='outcome units',n=n)
            nv.append(dict(result_id=row['result_id'],metric=row['metric'],method=m,reference=ref,cohort=cohort,
                           unit=row['unit'],value=f'{v:.16f}',n=n))
            claims.append(dict(**row,claim_id=id+'_'+typ,location=f'Main Table 1 row {j+1}: {typ}',shown=f'{v:.3f}',places=3))
        if id=='radius':
            for suffix,v in zip(('gain','gainlo','gainhi'),(-p[0],-p[2],-p[1])):
                row=dict(row_id=suffix,arm='TwoHop over Linear',metric='MAE improvement',unit='outcome units',split='main',
                         cohort=cohort,denominator='paired experiments',n=n,aggregation='mean paired absolute-error improvement',scope=cohort,value=v)
                wrows.append(row)
                wclaims.append(dict(id=suffix,value_row=suffix,op='identity',digits=3))
    dst.mkdir(parents=True,exist_ok=True)
    emit(dst/'recomputed-results.csv',nv)
    (dst/'review-claims.json').write_text(json.dumps(claims,indent=2)+'\n')
    emit(dst/'writer-rows.csv',wrows)
    (dst/'writer-claims.json').write_text(json.dumps(wclaims,indent=2)+'\n')
    for r in csv_rows(fig/'cubic_points.csv'):
        v=checks[r['point'],r['panel'],'Cubic',r['series'],'mae']
        for k,x in zip(('y','lower','upper'),v): close(r[k],x)
        assert int(r['n'])==n
    for r in csv_rows(fig/'decomposition_points.csv'):
        for metric in ('proj','indiv','grouped','ideal'):
            close(r[metric],checks[r['graph'],r['design'],r['dgp'],r['method'],metric][0])
    for metric in ('mae','rmse'):
        tab=(fig/f'stanford_{metric}.tex').read_text().splitlines()
        for d in P['designs']:
            for f in P['dgps']:
                vals=' & '.join(f'{checks["Stanford3",d,f,m,metric][0]:.2f}' for m in P['methods'])
                label='No spillover' if f=='None' else f
                assert any(line.startswith(f'{d[0]} / {label} & {vals}') for line in tab)
    print(f'Independent verification passed: {len(expected)} cells, {len(data)*n} rows, seven metrics with intervals, primary contrasts, point ledgers and Stanford table cells.')


def main():
    p=argparse.ArgumentParser(); p.add_argument('--plan',type=Path,default=Path('plan.json'))
    p.add_argument('--raw',type=Path,default=Path('results/main')); p.add_argument('--generated',type=Path,default=Path('paper/generated'))
    p.add_argument('--out',type=Path,default=Path('audit/recomputed')); p.add_argument('--replay',type=Path)
    a=p.parse_args(); audit(a.plan,a.raw,a.generated,a.out)
    if a.replay:
        P=json.loads(a.plan.read_text())
        for g in P['graphs']:
            name=g[0]+'.csv'; x=(a.raw/name).read_bytes(); y=(a.replay/name).read_bytes()
            assert x==y, name
            print('Exact replay:',name,sha256(x).hexdigest())

if __name__=='__main__':
    main()

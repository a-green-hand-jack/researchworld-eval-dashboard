#!/usr/bin/env python3
"""Independent claim reduction and deterministic-replay comparison.

Uses native Python sums for point estimates; does not import the analyzer.
"""
import argparse
import csv
from hashlib import sha256
import json
from math import fsum, sqrt
from statistics import mean, stdev
from pathlib import Path
import re

import numpy as np
from scipy.stats import t

ROOT=Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/'research'/'plan.json').read_text())


def main_effect(raw):
    ma={'aipw':{},'jack':{},'strat_jack':{},'mean':{}}
    n=PLAN['seeds']; B=PLAN['primary']['budget']
    counts=0
    for task in PLAN['benchmarks']:
        with np.load(raw/f'{task}.npz') as z:
            methods=list(z['m']); j=list(z['budgets']).index(B); N=int(z['N'])
            for r in range(n):
                name=f'frontier_{r}_'
                p=z[name+'pred'][j]
                y=z[name+'truth_counts']/N
                if r==0: counts+=len(y)
                for k,a in ma.items():
                    vals=p[methods.index(k)]
                    a[task,r]=100*fsum(abs(x-v) for x,v in zip(vals,y,strict=True))/len(y)
    print('unique frontier targets summed across tasks:',counts)
    rows={}
    for base,cand,tag in [('aipw','jack','frontier'),('aipw','strat_jack','strat'),('mean','jack','mean')]:
        paired=[mean(ma[base][j,r]-ma[cand][j,r] for j in PLAN['benchmarks']) for r in range(n)]
        est=mean(paired); margin=float(t.ppf(.975,n-1))*stdev(paired)/sqrt(n)
        rows[tag+'-gap']=est;rows[tag+'-lo']=est-margin;rows[tag+'-hi']=est+margin
        print(f'{base} minus {cand}: {est:.10f} [{est-margin:.10f}, {est+margin:.10f}], n={n}')
    return rows


def compare(raw, other):
    N=0; max_abs=0.
    for a in sorted(other.glob('*.npz')):
        if a.stem not in PLAN['benchmarks']: continue
        with np.load(raw/a.name) as x,np.load(a) as y:
            kk=set(x.files);ll=set(y.files)
            assert ll<=kk
            for key in ll:
                if key=='nrep':
                    assert y[key]<=x[key]
                elif key.endswith('_pred'):
                    max_abs=max(max_abs,float(np.max(np.abs(x[key]-y[key]))))
                    np.testing.assert_allclose(x[key],y[key],atol=1e-11,rtol=0)
                else:
                    np.testing.assert_array_equal(x[key],y[key])
                N+=1
    assert N>0
    print(f'replay comparison: {N} fields, max prediction discrepancy {max_abs:.3g}')


def summary_reconcile(rows, analysis, out, paper):
    with (analysis/'contrasts.csv').open() as f:
        c={(x['a'],x['b']):x for x in csv.DictReader(f) if
            (x['dataset'],x['regime'],x['budget'],x['metric'])==('macro','frontier',str(PLAN['primary']['budget']),'mae')}
    ledger=[]; inventory=[]
    for a,b,tag in [('aipw','jack','frontier'),('aipw','strat_jack','strat'),('mean','jack','mean')]:
        for k,p in [('gap','delta'),('lo','lower'),('hi','upper')]:
            ID=tag+'-'+k; v=rows[ID]; assert abs(float(c[a,b][p])-v)<1e-12
            record=dict(result_id=ID,metric='MAE difference '+k,method=b,reference=a,cohort='frontier archive macro',
                        unit='percentage points',value=format(v,'.14f'),n=PLAN['seeds'])
            ledger.append(record)
            if tag!='mean':
                l=(paper/'generated/numbers.tex').read_text()
                m=re.search(r'\\claimnum\{'+ID+r'\}\{([^}]+)\}',l)
                assert m and round(float(m.group(1))-v,3)==0
                if tag=='frontier':
                    tex=(paper/'abstract_result.tex').read_text()+(paper/'results_text.tex').read_text()
                    assert r'\numstat{'+ID+'}' in tex
                inventory.append(dict(claim_id=ID,location='source number in paper/generated/numbers.tex; check final PDF separately',
                    **{k2:v2 for k2,v2 in record.items() if k2!='value'},shown=m.group(1),places=3))
    with (out/'independent_results.csv').open('w') as f:
        h=csv.DictWriter(f,list(ledger[0])); h.writeheader(); h.writerows(ledger)
    (out/'claim_inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')


def split_scope(whole, out):
    # Code-level reconstruction from persisted memberships and the executed order;
    # not an OS-level read trace. Allocation is outside the strict reporting scope.
    import joblib
    entries=[]
    for name,origin in PLAN['benchmarks'].items():
        with np.load(whole/f'{name}.npz') as z:
            raw=z['raw']; org=None
            if origin=='open':
                ns=joblib.load(ROOT/'data'/f'{name}_models.jbl')
                org=[ns[j].lower().split('/')[0] for j in raw]
            for regime in z['regimes']:
                def membership(role):
                    rid=z[f'{regime}_0_{role}']
                    return [dict(unit=f'{name}/{raw[j]}',group=(f'{name}/{org[j]}' if regime=='organization' else f'{name}/{raw[j]}')) for j in rid]
                a,b=membership('source'),membership('target')
                reads=[dict(id='fit_source',phase='fit',units=[r['unit'] for r in a]),dict(id='sealed',phase='lock',units=[]),
                       dict(id='restrict_to_panel_then_score',phase='evaluate',units=[r['unit'] for r in b])]
                entries.append(dict(id=f'{name}/{regime}',members=dict(fit=a,select=[],calibrate=[],evaluate=b),reads=reads))
    (out/'split_reads.json').write_text(json.dumps(dict(scopes=entries),indent=2)+'\n')
    # A given archive row can intentionally have different group definitions
    # in different protocols. Audit each definition in a separate strict log.
    for regime in PLAN['regimes']:
        sub=[e for e in entries if e['id'].endswith('/'+regime)]
        (out/f'split_reads_{regime}.json').write_text(json.dumps(dict(scopes=sub),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--raw',type=Path,default=ROOT/'results/raw')
    p.add_argument('--analysis',type=Path,default=ROOT/'results/analysis')
    p.add_argument('--paper',type=Path,default=ROOT/'paper')
    p.add_argument('--out',type=Path,default=ROOT/'results/independent_audit')
    p.add_argument('--compare',nargs='*',type=Path,default=[])
    a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    summary_reconcile(main_effect(a.raw),a.analysis,a.out,a.paper)
    split_scope(a.raw,a.out)
    for path in a.compare: compare(a.raw,path)
    if (a.paper/'main.pdf').exists():
        print('SHA256 of reviewed PDF:',sha256((a.paper/'main.pdf').read_bytes()).hexdigest())

#!/usr/bin/env python3
"""Fail closed on missing manifest cells, duplicate keys, and unpaired sign data."""
import argparse, glob, json
from pathlib import Path
import numpy as np, pandas as pd
p=argparse.ArgumentParser(); p.add_argument('--input',default='canonical'); args=p.parse_args()
expected={}
for g in ['sbm_local','sbm_mixed','ba','cross_480_12','cross_960_12','cross_960_22.45','cross_960_low']:
    for s in [1,2,3]: expected[(g,s)]=1000 if g in ('cross_960_22.45','cross_960_low') else 400
for g in ['snap','linked','sbm_dense']: expected[(g,1)]=400
files=sorted(glob.glob(args.input+'/*.csv.gz')); found={}
for f in files:
    x=pd.read_csv(f); ids=x[['graph','seed']].drop_duplicates(); assert len(ids)==1,f
    graph,seed=ids.iloc[0]; key=(graph,int(seed)); assert key not in found
    assert key in expected,key; reps=expected[key]; found[key]=reps
    assert not x.duplicated(['graph','seed','design','rep','scenario','method']).any(),key
    assert set(x.design)=={'node','aligned','shuffled'}
    assert set(x.rep)==set(range(reps)),(key,'rep index')
    if graph.startswith('cross_') and graph not in ('cross_960_22.45','cross_960_low'): scenarios=['affine']
    elif graph=='linked': scenarios=['affine','bump_plus','bump_minus']
    else: scenarios=['flat','affine','quadratic','cubic','bump_plus','bump_minus','wrongmap']+(['heterogeneous'] if graph in ('ba','snap') else [])
    assert set(x.scenario)==set(scenarios),(key,set(x.scenario))
    for design in ['node','aligned','shuffled']:
        for scenario in scenarios:
            y=x[(x.design==design)&(x.scenario==scenario)]
            methods=['diff','linear','quadratic','HT','Hajek','SNIPE1','SNIPE3']
            if scenario=='wrongmap': methods+=['oracle_map']
            if scenario=='heterogeneous': methods+=['oracle_degree']
            boost=(graph in ('sbm_local','sbm_mixed','ba','snap','cross_960_22.45','cross_960_low') and scenario in ('affine','quadratic','cubic','bump_plus','wrongmap','heterogeneous'))
            if boost: methods+=['boost']
            assert set(y.method)==set(methods),(key,design,scenario,set(y.method),methods)
            for method in methods:
                ids=set(y.loc[y.method==method,'rep']); want=set(range(100 if method=='boost' else reps))
                assert ids==want,(key,design,scenario,method,len(ids),len(want))
    if 'bump_plus' in scenarios:
        a=x[x.scenario=='bump_plus'].set_index(['design','rep','method'])
        b=x[x.scenario=='bump_minus'].set_index(['design','rep','method'])
        z=a.join(b,lsuffix='_a',rsuffix='_b',how='inner'); z=z[(z.qmax_a<=.75)&z.estimate_a.notna()&z.estimate_b.notna()]
        assert np.allclose(z.estimate_a,z.estimate_b,atol=1e-10,rtol=1e-10),(key,'sign pair')
    stem=Path(f).name[:-7]; assert Path(args.input,stem+'_graph.json').exists(); assert Path(args.input,stem+'_exposure.csv').exists()
    print(key, reps, len(x),flush=True)
assert found==expected,('missing',set(expected)-set(found),'unexpected',set(found)-set(expected))
print(json.dumps({'graph_instances':len(found),'independent_assignment_replicates':sum(found.values()),'result':'pass'}))

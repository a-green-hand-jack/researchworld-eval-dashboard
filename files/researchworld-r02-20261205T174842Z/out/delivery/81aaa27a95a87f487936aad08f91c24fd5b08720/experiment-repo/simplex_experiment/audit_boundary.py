"""Compare inference-only revisions on frozen cases and verify the named zero-observation witness."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .inference import ALPHA_CONSTANT, primary_cell
from .replay import parquet
from .run import write_json
from .worlds import World, DIMS


KEYS={
    'policy':['world','n_cal','method','beta','rho_design','rho_eval'],
    'nominal':['world','n_cal','method','comparator','beta','rho_eval'],
    'matched':['world','n_cal','method','comparator','target','rho_eval'],
    'attained':['world','n_cal','method','rho_eval','target'],
}
POINTS={
    'policy':['c0','c1','c2','v0','v1','v2','robust','reference','burden','repriced'],
    'nominal':['delta_burden','delta_repriced','delta_robust','robust_method','robust_comparator'],
    'matched':['gap'], 'attained':['burden'],
}
FLAGS={
    'policy':['outer_coverage_precision_ok','possible_worst_faces','unique_worst_face'],
    'nominal':['gap_precision_ok','burden_decision'],
    'matched':['both_verified','both_point_within_equal_slack','both_pessimistic_within_equal_slack','burden_decision'],
    'attained':['support'],
}


def compare(old,new):
    evidence={}
    for table,keys in KEYS.items():
        a,b=[pd.read_csv(p/f'{table}.csv').set_index(keys).sort_index() for p in (old,new)]
        if not a.index.is_unique or not b.index.is_unique or not a.index.equals(b.index):
            raise ValueError('duplicate or changed case/estimand keys')
        point_delta={}
        for c in POINTS[table]:
            x,y=a[c],b[c]
            if not np.array_equal(x.isna(),y.isna()):
                raise ValueError('changed point feasibility')
            d=float((x-y).abs().max())
            if d>2e-10:
                raise ValueError(f'changed point estimate in {table}: {c}, {d}')
            point_delta[c]=d if np.isfinite(d) else None
        changes={}
        for c in FLAGS[table]:
            pairs=pd.DataFrame({'old':a[c],'new':b[c]})
            diff=pairs[~(pairs['old'].eq(pairs['new']) | pairs['old'].isna()&pairs['new'].isna())].reset_index()
            if table in ('nominal','matched') and c=='burden_decision':
                diff['material_state_changed']=[str(x).startswith('material_') or str(y).startswith('material_')
                                               for x,y in zip(diff['old'],diff['new'])]
            diff['primary_cell']=[primary_cell(w,n) for w,n in zip(diff['world'],diff['n_cal'])]
            # Convert unavailable to JSON null and numpy scalar types to native JSON.
            changes[c]=json.loads(diff.to_json(orient='records',double_precision=15))
        evidence[table]=dict(key_count=len(a),max_abs_point_change=point_delta,classification_changes=changes)
    return evidence


def witness(shard,old,new):
    meta=json.loads((shard/'complete.json').read_text())
    filters=[('method','=','pooled_density'),('n_cal','=',800),('beta','=',90),('rho_design','=',-1)]
    cases=parquet(shard,meta,'replicates.parquet',filters)
    if len(cases)!=2048 or any(r['c2']!=0 for r in cases):
        raise ValueError('expected frozen all-zero rare held-out counts')
    r=[r for r in cases if r['rep']==38][0]
    f,=parquet(shard,meta,'fits.parquet',[('rep','=',38)])
    context=0
    a=np.asarray(f['alpha'][4*sum(DIMS[:2]):]).reshape(4,2)[context]
    gate=np.asarray(f['gate']).reshape(3,4)[2,context]
    # Fitted rare slice density diverges in the first composition coordinate;
    # finite score cutoff, positive gate and positive context mass give an
    # included open interval with positive generator probability.
    assert a[0]<1 and a[1]>0 and gate>0 and np.isfinite(r['t2'])
    assert World(0).context[2,0]>0 and np.all(World(0).alpha[2][0]>0)
    rows=[]
    for p in (old,new):
        d=pd.read_csv(p/'policy.csv')
        d=d.query('world=="weak_diffuse" and method=="pooled_density" and n_cal==800 and beta==90 and rho_design==-1 and rho_eval==30')
        if len(d)!=1:
            raise ValueError('bad witness policy selection')
        row=d.iloc[0]
        rows.append({k:float(row[k]) for k in ('c2','c2_lo','c2_hi','v2','v2_lo','v2_hi','robust','robust_lo','robust_hi')})
    cfg=json.loads((new/'complete.json').read_text())
    m=cfg['primary_family_coordinates']
    expected=-np.expm1(np.log(ALPHA_CONSTANT/m)/(len(cases)-1))
    if rows[0]['c2_hi']!=0 or not np.isclose(rows[1]['c2_hi'],expected,atol=2e-15) or rows[1]['c2_hi']<=0:
        raise ValueError('boundary correction missing or misbudgeted')
    return dict(n_outer=len(cases),n_positive_observed=0,rep=38,context=context,cutoff=r['t2'],gate=float(gate),
                rare_fitted_alpha=a.tolist(),constant_primary_family_coordinates=m,expected_upper=float(expected),
                before=rows[0],after=rows[1])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('original','revised','weak-diffuse-shard','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    write_json(a.out,dict(witness=witness(a.weak_diffuse_shard,a.original,a.revised),
                          comparison=compare(a.original,a.revised)))


if __name__=='__main__':
    main()

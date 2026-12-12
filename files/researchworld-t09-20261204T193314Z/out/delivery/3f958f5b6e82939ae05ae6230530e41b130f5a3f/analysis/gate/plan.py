"""Freeze primary draw counts and curvature crossing probes using the independent pilot."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from gate.design import SPECS
from gate.estimators import Z95, SIGMA
from gate.simulate import CORE

H = dict(bias=.025, mse=.05, rate=.015)
MIN, CAP = 1000, 5000
MIN_PILOT_SUCCESS = 30


def load_shards(root,prefix,name):
    paths=sorted(root.glob(f'{prefix}.{name}.*.parquet'))
    if not paths:
        raise FileNotFoundError(f'No {prefix} shards for {name} under {root}')
    return pd.concat(map(pd.read_parquet,paths),ignore_index=True)


def masked_influence(x, valid):
    return np.where(valid,x-x[valid].mean(),0.)/valid.mean()


def plan_graph(spec,geo,fits):
    ds=sorted(geo['design'].unique())
    r=geo.rep.nunique()
    gs={d:geo[geo.design==d].sort_values('rep') for d in ds}
    for dd in gs.values():
        assert np.array_equal(dd.rep.to_numpy(),np.arange(r))
    audit={d:(gs[d]['U'].to_numpy(),gs[d]['T'].to_numpy()**2) for d in ds}
    fs={(a,b):df.sort_values('rep') for (a,b),df in fits.groupby(['design','dgp'])}
    for df in fs.values():
        assert np.array_equal(df.rep.to_numpy(),np.arange(r))
    rows=[]
    def add(name,category, y, valid=None, x=None, valid_x=None):
        # y and x refer to aligned-minus-shuffled or method-minus-comparator, in that order.
        v=np.ones(r,dtype=bool) if valid is None else valid
        vx=np.ones(r,dtype=bool) if valid_x is None else valid_x
        n, nx=int(v.sum()),int(vx.sum()) if x is not None else None
        k=H[category]
        notes=[]
        s=estimate=None
        if n<MIN_PILOT_SUCCESS or (nx is not None and nx<MIN_PILOT_SUCCESS):
            needed=CAP+1
            notes.append('fewer_than_30_successful_pilot_replicates')
        else:
            influence=masked_influence(y,v)
            estimate=y[v].mean()
            if x is not None:
                influence -= masked_influence(x,vx)
                estimate -= x[vx].mean()
            s=np.std(influence,ddof=1)
            if category=='rate':
                # Boundary indicators might have rare failures unobserved by the pilot.
                boundary1=np.ptp(y[v])==0
                boundary2=x is not None and np.ptp(x[vx])==0
                if boundary1 or boundary2 or s==0.:
                    def bound(xx,vv):
                        if np.ptp(xx[vv])==0:
                            # Exact two-sided 95% binomial upper bound on the unseen event.
                            rare=min(.5,-np.expm1(np.log(.025)/vv.sum()))
                            return np.sqrt(rare*(1-rare)/vv.mean())
                        return np.std(masked_influence(xx,vv),ddof=1)
                    upper=bound(y,v)+(bound(x,vx) if x is not None else 0.)
                    s=max(s,upper)
                    notes.append('conservative_boundary_rate_variance')
            needed=int(np.ceil((Z95*s/k)**2))
        rows.append(dict(metric=name,category=category,estimate=estimate,R_required=needed,sd_influence=s,
                         half_width_goal=k,n_valid=n,n_comparator=nx,notes=notes))

    combos=[('aligned','shuffled')]
    if 'aligned_r2' in ds:
        combos.append(('aligned_r2','shuffled_r2'))
    crossing=[]
    extras=[]
    for a,b in combos:
        ua,ta=audit[a]; ub,tb=audit[b]
        sa,sb=np.isfinite(ua),np.isfinite(ub)
        add(f'{a}-{b}:affine_success','rate',sa.astype(float),x=sb.astype(float))
        if sa.sum() and sb.sum():
            du,dt=ua[sa].mean()-ub[sb].mean(),ta[sa].mean()-tb[sb].mean()
            cross=float(np.sqrt(-du/dt)) if du*dt<0 else None
            crossing.append(dict(aligned=a,shuffled=b,delta_EU=du,delta_ET2=dt,crossing_M_over_sigma=cross))
            if cross is not None and .06<=cross<=20 and not extras:
                extras=[float(.5*cross*SIGMA),float(2*cross*SIGMA)]
        for dgp in CORE:
            ma=fs[a,dgp].est_affine.to_numpy()-1
            mb=fs[b,dgp].est_affine.to_numpy()-1
            va,vb=np.isfinite(ma),np.isfinite(mb)
            for case,aa,bb in [('bias',ma,mb),('mse',ma**2,mb**2)]:
                add(f'{a}-{b}:{dgp}:own_{case}',case,aa,va,bb,vb)
            add(f'{a}-{b}:{dgp}:joint_mse','mse',ma**2-mb**2,va&vb)
    for (d,dgp),df in fs.items():
        aff=df.est_affine.to_numpy()-1
        v=np.isfinite(aff)
        add(f'{d}:{dgp}:affine_bias','bias',aff,v)
        for m in ('plain','aware'):
            h=Z95*SIGMA*np.sqrt(audit[d][0])
            if m=='aware':
                h+=df.M_audit.to_numpy()*np.sqrt(audit[d][1])
            add(f'{d}:{dgp}:{m}_coverage','rate',(np.abs(aff)<=h).astype(float),v)
        if dgp in CORE or dgp in ('vary_slopes','wrong_map'):
            rivals=['quad','boost','snipe3'] if spec.anchors else ['quad']
            if dgp=='wrong_map':
                rivals+=['oracle']
            if dgp=='vary_slopes':
                rivals+=['interaction']
            for rival in rivals:
                other=df[f'est_{rival}'].to_numpy()-1
                use=v&np.isfinite(other)
                add(f'{d}:{dgp}:{rival}-affine:joint_mse','mse',other**2-aff**2,use)
                if rival=='boost':
                    fa,fb=df.factual_affine.to_numpy(),df.factual_boost.to_numpy()
                    add(f'{d}:{dgp}:boost-affine:joint_factual_mse','mse',fb-fa,use&np.isfinite(fa)&np.isfinite(fb))
    R=min(CAP,max(MIN,*[m['R_required'] for m in rows]))
    return dict(R=R,pilot_R=r,request_count_above_cap=sum(m['R_required']>CAP for m in rows),
                pilot_geometry=crossing,additional_quadratic_M=extras,precision_cases=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',type=Path,default=Path('build/pilot'))
    p.add_argument('--out',type=Path,default=Path('primary_plan.json'))
    a=p.parse_args()
    graphs={}
    for s in SPECS:
        if s.family=='linked':
            continue
        data={k:load_shards(a.pilot,k,s.name) for k in ('geometry','fits')}
        graphs[s.name]=plan_graph(s,data['geometry'],data['fits'])
        d=graphs[s.name]
        print(f"{s.name:28} R={d['R']} cap={d['request_count_above_cap']} extra={d['additional_quadratic_M']}")
    a.out.write_text(json.dumps(dict(min_R=MIN,cap_R=CAP,half_widths=H,graphs=graphs),indent=2)+'\n')


if __name__=='__main__':
    main()

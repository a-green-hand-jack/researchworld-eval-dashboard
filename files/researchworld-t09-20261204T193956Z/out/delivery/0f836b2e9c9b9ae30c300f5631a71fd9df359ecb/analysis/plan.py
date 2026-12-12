"""Convert only the disjoint pilot into frozen primary repeat counts and curvature settings."""
from pathlib import Path
import argparse
import json
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

from graphs import BOARDS, CORE, M, DESIGNS
from run import STAGE

H = dict(bias=.025, loss=.05, rate=.015, factual_mse=.05)
Z = NormalDist().inv_cdf(.975)
MIN = 1000
MAX = 5000
PILOT_N = 200


def influence(x, eligible=None):
    x = np.asarray(x, dtype=float)
    eligible = np.isfinite(x) if eligible is None else np.asarray(eligible, dtype=bool)&np.isfinite(x)
    if not eligible.any():
        return None
    v = np.zeros(len(x))
    v[eligible] = (x[eligible]-np.mean(x[eligible]))/eligible.mean()
    return v


def requirement(v, h, rate_p=None, n_valid=None):
    if v is None or (n_valid is not None and n_valid<20):
        return None
    s = float(v.std(ddof=1))
    if rate_p is not None and s==0.:
        # At a degenerate pilot boundary use conservative Bernoulli variance.
        s=.5/np.sqrt(rate_p)
    return max(1, math.ceil((Z*s/h)**2))


def plan_board(b, folder):
    p=folder/b.name
    assert json.loads((p/'complete.json').read_text())['stage']=='pilot'
    f=pd.read_parquet(p/'fits.parquet')
    g=pd.read_parquet(p/'geometry.parquet')
    a,s=[g[g.design==d].sort_values('rep') for d in ('aligned','shuffled')]
    du=float(a.U.mean()-s.U.mean())
    dt=float((a['T']**2).mean()-(s['T']**2).mean())
    reqs={}
    def add(key,x,typ,rate=False,eligible=None):
        x=np.asarray(x,dtype=float)
        m=np.isfinite(x) if eligible is None else np.isfinite(x)&eligible
        p=float(m.mean())
        reqs[key]=requirement(influence(x,m),H[typ],p if rate else None,int(m.sum()))
    def paired(key,x,y,typ,joint=True,rate=False):
        x,y=np.asarray(x,dtype=float),np.asarray(y,dtype=float)
        n=int((np.isfinite(x)&np.isfinite(y)).sum()) if joint else min(int(np.isfinite(x).sum()),int(np.isfinite(y).sum()))
        if joint:
            add(key,x-y,typ,rate=rate)
        else:
            u,v=influence(x),influence(y)
            reqs[key]=None if u is None or v is None else requirement(u-v,H[typ],1. if rate else None,n)
    assert all(len(g[g.design==d])==PILOT_N for d in DESIGNS)
    add('alignment:success',a.success.to_numpy(dtype=float)-s.success.to_numpy(dtype=float),'rate',rate=True)
    if b.family=='linked':
        for d in DESIGNS:
            gg=g[g.design==d]
            add(d+':support_event',gg.support_event,'rate',rate=True)
            for scenario in ('bump_pos','bump_neg'):
                x=f[(f.design==d)&(f.scenario==scenario)]
                add(d+':'+scenario+':bias',x.error,'bias')
                add(d+':'+scenario+':loss',x.loss,'loss')
    else:
        aff=f[f.method=='affine']
        for scenario in CORE:
            cells=[aff[(aff.scenario==scenario)&(aff.design==d)].sort_values('rep') for d in ('aligned','shuffled')]
            for col,typ in [('loss','loss'),('error','bias')]:
                for joint in (False,True):
                    paired(f'alignment:{scenario}:{col}:{"joint" if joint else "own"}',cells[0][col],cells[1][col],typ,joint=joint)
        for (d,sc),a0 in aff.groupby(['design','scenario']):
            a0=a0.sort_values('rep')
            add(f'{d}:{sc}:success',a0.success,'rate',rate=True)
            add(f'{d}:{sc}:bias',a0.error,'bias')
            for col in ('plain_cover','aware_cover'):
                add(f'{d}:{sc}:{col}',a0[col],'rate',rate=True)
            for method in ('quadratic','boosted','snipe3','oracle_map','oracle_slopes'):
                x=f[(f.design==d)&(f.scenario==sc)&(f.method==method)].sort_values('rep')
                if x.empty:
                    continue
                for col,typ in [('loss','loss'),('error','bias')]:
                    paired(f'{d}:{sc}:{method}:{col}',x[col],a0[col],typ)
                if method!='snipe3':
                    paired(f'{d}:{sc}:{method}:factual',x.factual_mse,a0.factual_mse,'factual_mse')
    numeric=[r for r in reqs.values() if r is not None]
    finite_req=max(numeric,default=0)
    n_missing=sum(r is None for r in reqs.values())
    requested=max(MIN,finite_req,MAX if n_missing else 0)
    return dict(requested=requested,finite_requested=finite_req,cap_binds=requested>MAX, missing_or_sparse=n_missing,
                pilot_delta_U=du,pilot_delta_T2=dt,requirements=reqs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    blocks={b.name:plan_board(b,a.pilot) for b in BOARDS}
    families={}
    for fam in dict.fromkeys(b.family for b in BOARDS):
        names=[b.name for b in BOARDS if b.family==fam]
        r=max(blocks[x]['requested'] for x in names)
        du=np.mean([blocks[x]['pilot_delta_U'] for x in names]); dt=np.mean([blocks[x]['pilot_delta_T2'] for x in names])
        cross=math.sqrt(-du/dt) if du*dt<0 else None
        # Scope a practical curvature range in advance. If a pilot geometry
        # tradeoff suggests a crossing, check a least-favorable witness at
        # half and twice that ratio. Never tune to primary outcomes.
        extra={} if cross is None or not .125<=cross<=32. or fam=='linked' else {
            'quadratic_cross_lo':round(.5*cross,8),'quadratic_cross_hi':round(2.*cross,8)}
        families[fam]=dict(reps=min(r,MAX),graphs=names,pilot_pool_delta_U=float(du),pilot_pool_delta_T2=float(dt),
                           pilot_cross_r=cross,extra_quadratic=extra)
    out=dict(pilot_stage_seed=STAGE['pilot'],primary_stage_seed=STAGE['primary'],pilot_reps=PILOT_N,
             minimum=MIN,maximum=MAX,targets=H,main_curvature=M,blocks=blocks,families=families)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    for k,v in families.items():
        print(k,v)


if __name__=='__main__':
    main()

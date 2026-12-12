"""Fixed-time sensitivity and readout comparisons; these effects are secondary."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from contextlib import nullcontext
from pathlib import Path

import numpy as np
from scipy.stats import t

from .analyze import PRIMARY, first_sustained, get_tape, load_panel, gap
from .lock import verify_source
from .worker import config_for, read_plan, sha


def score_at(raw,name,u):
    ticks,values=get_tape(raw,name)
    j=np.searchsorted(ticks,u)
    return values[j] if j<len(ticks) and ticks[j]==u else None


def readout_grid(cfg):
    stride=cfg['cadence']; H=cfg['horizon']
    return sorted({int(np.ceil(H*frac/stride))*stride for frac in (.05,.10,.25,.50)})


def readouts(row,raw,cfg):
    # Selection only on a recorded elapsed-time opportunity / available score, not G.
    sizes=[row['n_train'],row['n_holdout'],row['prime']**2]
    for arm,offset0 in [('BF',row['N_F']),('B0',0)]:
        if arm=='BF' and not row['fork_valid']:
            continue
        for age in readout_grid(cfg):
            u=offset0+age
            if u>cfg['horizon']:
                continue
            triple=[score_at(raw,x,u) for x in ('N',arm+'_old',arm)]
            if any(v is None for v in triple):
                continue
            newcomer=score_at(raw,arm+'_new',u)
            for scope, n, (base,old,full,extra) in zip(('train','holdout','all'),sizes,zip(*triple,newcomer,strict=True),strict=True):
                yield dict(panel=row['panel'],block=row['block'],arm=arm,scope=scope,update=u,newborn_age=age,denominator=n,
                    N_correct=int(base[0]),old_correct=int(old[0]),full_correct=int(full[0]),
                    new_margin=float(extra[1]),full_vs_old_acc=float((full[0]-old[0])/n),
                    old_vs_N_acc=float((old[0]-base[0])/n),full_vs_N_acc=float((full[0]-base[0])/n),
                    full_vs_old_margin=float(full[1]-old[1]),old_vs_N_margin=float(old[1]-base[1]),
                    full_vs_N_margin=float(full[1]-base[1]),full_equiv_margin=float(full[3]),
                    old_equiv_margin=float(old[3]),N_equiv_margin=float(base[3]),
                    full_residual_rms=float(full[4]),old_residual_rms=float(old[4]),N_residual_rms=float(base[4]))


def cap_sensitivity(row,raw,H2,cfg):
    times={};sizes=[row['n_train'],row['n_holdout']]
    H=cfg['horizon']
    for arm in ('N','W','BF'):
        U,X=get_tape(raw,arm)
        if arm=='BF':
            if row['fork_attach'] and not row['fork_valid']:
                times[arm]=[None,None];continue
            nU,nX=get_tape(raw,'N');i=nU<=row['N_F'] if row['fork_attach'] else np.ones(len(nU),dtype=bool)
            U=np.concatenate((nU[i],U));X=np.concatenate((nX[i],X))
        measure=U<=H2
        vals=[first_sustained(U[measure],X[measure,j,0],sizes[j],k) for j,k in enumerate((99,95))]
        times[arm]=[v if v is not None else (H2 if H2 in U else None) for v in vals]
    def cl(a):
        f,g=times[a];d=gap(g,f)
        return (None if d is None else max(0,d),f,g,None if d is None else max(0,-d))
    out={k:(d/H if d is not None else None) for k,d in zip(PRIMARY[:4],
        (gap(v,u) for u,v in zip(cl('N'),cl('W'),strict=True)),strict=True)}
    d=gap(times['BF'][1],times['N'][1]);out['fork_G']=d/H if d is not None else None
    return dict(panel=row['panel'],block=row['block'],short_horizon=H2,scale_horizon=H)|out


def mean_interval(values):
    v=np.array([x for x in values if x is not None],dtype=float)
    n=len(v);m=float(v.mean()) if n else None
    h=float(t.ppf(.975,n-1)*v.std(ddof=1)/np.sqrt(n)) if n>1 else None
    return dict(n=n,mean=m,pointwise_t95=[m-h,m+h] if h is not None else None)


def aggregate(rows,group_fields,metrics):
    groups=defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in group_fields)].append(r)
    return [dict(zip(group_fields,key,strict=True))|{k:mean_interval([r[k] for r in records]) for k in metrics}
        for key,records in sorted(groups.items())]


def save(path,records):
    if not records:
        return
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('plan','raw','out'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--panels',nargs='+',required=True)
    a=p.parse_args();plan=read_plan(a.plan); amended=verify_source(a.plan,plan);a.out.mkdir(parents=True,exist_ok=True)
    reads=[]; caps=[]
    for panel in a.panels:
        cfg=config_for(plan,panel);stride=cfg['cadence']
        rows,missing=load_panel(a.plan,plan,panel,a.raw)
        assert not missing
        for row,_,path in rows:
            # A terminal producer disposition has design membership but no
            # scored checkpoints; optional caps carry unknown signed shifts.
            raw_context = np.load(path,allow_pickle=False) if path is not None else nullcontext({})
            with raw_context as raw:
                if 'BF' in cfg['arms']:
                    reads.extend(readouts(row,raw,cfg))
                if set(('N','BF','W')).issubset(cfg['arms']):
                    for f in (.5,.75):
                        caps.append(cap_sensitivity(row,raw,int(cfg['horizon']*f)//stride*stride,cfg))
    save(a.out/'readout_pairs.csv',reads);save(a.out/'short_caps.csv',caps)
    result=dict(plan_sha256=sha(a.plan),analysis_amendment_sha256=amended,interval='paired pointwise t across scored blocks; conditional if not all blocks scored',
        readout=aggregate(reads,('panel','arm','scope','newborn_age'),('new_margin','full_vs_old_acc','old_vs_N_acc',
            'full_vs_N_acc','full_vs_old_margin','old_vs_N_margin','full_vs_N_margin','full_equiv_margin',
            'old_equiv_margin','N_equiv_margin','full_residual_rms','old_residual_rms','N_residual_rms')),
        short_caps=aggregate(caps,('panel','short_horizon','scale_horizon'),PRIMARY))
    (a.out/'secondary.json').write_text(json.dumps(result,allow_nan=False,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main()

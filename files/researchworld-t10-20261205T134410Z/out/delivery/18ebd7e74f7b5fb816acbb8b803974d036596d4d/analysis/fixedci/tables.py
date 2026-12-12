"""Stage 1: fit and certify tables without consulting frame gold compositions."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from math import comb
from pathlib import Path
from time import perf_counter

import numpy as np

from .baselines import blw, check_exact, pooled_equal_tail, stratum_sidak
from .cases import real_frames, proportional, synthetic_frames
from .exact import LAWS, D, Experiment, Table, allocation_weights, design_risk
from .solve import Compact, box, profile_lr


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
    tmp.replace(path)


def pair(lo,hi):
    return {'lo':float(lo),'hi':float(hi),'lo_rational':str(lo),'hi_rational':str(hi)}


def tag(design):
    return '-'.join(map(str,design))


def cond_file(root,design,n1):
    return root/'tables'/'conditional'/tag(design)/str(n1)


def pool_file(root,N,n):
    return root/'tables'/'pooled'/tag((N,n))


def save(path, tables, meta):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,**{k+'_'+c:getattr(t,c) for k,t in tables.items() for c in ('a','b')})
    tmp.replace(path.with_suffix('.npz'))
    write_json(path.with_suffix('.json'),meta)


def load(path):
    meta=json.loads(path.with_suffix('.json').read_text())
    with np.load(path.with_suffix('.npz'),allow_pickle=False) as z:
        tabs={k[:-2]:Table(z[k],z[k[:-2]+'_b']) for k in z.files if k.endswith('_a')}
    return tabs,meta


def candidate_forms(e, laws, compact_enabled):
    tabs={}; details={}; lower={}; deploy={}
    cp=Compact(e) if compact_enabled else None
    for law,w in laws.items():
        hull_lower,hull,info=box(e,w)
        tabs[law+'_hull']=hull
        details[law+'_hull']=info
        lower[law]=hull_lower
        deploy[law]=law+'_hull'
        if cp is not None:
            lo,t,m=cp.solve(w)
            details[law+'_compact']=m
            if t is not None:
                tabs[law+'_compact']=t
                lower[law]=max(lo,hull_lower)
                deploy[law]=law+'_compact'
    return tabs,details,lower,deploy


def skipped(design,n1,why):
    N0,N1,n=design
    return {'design':design,'n1':n1,'gate':why,'policy':{'directional':'logical','neutral':'logical',
       'count_directional':'logical','count_neutral':'logical','lr':'logical','lr_det':'logical','sidak':'logical'},
       'logical_full_width':(N0+N1-n)/(N0+N1),'logical_coverage':1.0}


def fit_cond(root, design, n1, resume):
    path=cond_file(root,design,n1)
    if resume and path.with_suffix('.json').exists():
        return
    N0,N1,n=design
    N=N0+N1
    if N>192 or (N==192 and n1!=proportional(N0,N1,n)):
        write_json(path.with_suffix('.json'),skipped(design,n1,'disabled_by_size_and_allocation'))
        return
    start=perf_counter()
    e=Experiment(N0,N1,n,n1)
    count=Experiment(N0,N1,n,n1,'count')
    laws={k:e.design(k) for k in LAWS}
    cw={k:count.design(k) for k in ('directional','neutral')}
    compact_enabled=N<=48 and n<=16
    tf,mf,lf,pf=candidate_forms(e,{k:laws[k] for k in cw},compact_enabled)
    tc,mc,lc,pc=candidate_forms(count,cw,compact_enabled)
    for k in tc:
        tf['count_'+k]=tc[k]
    mf.update({'count_'+k:v for k,v in mc.items()})
    lf.update({'count_'+k:v for k,v in lc.items()})
    pf.update({'count_'+k:'count_'+v for k,v in pc.items()})
    L,R,lmeta=profile_lr(e)
    tf.update(lr=L,lr_det=R,sidak=stratum_sidak(e))
    mf.update(lr=lmeta['lr'],lr_det=lmeta['lr_det'],sidak=check_exact(e,tf['sidak']))
    pf.update(lr='lr',lr_det='lr_det',sidak='sidak')
    # Store all deployed and alternative risk brackets for all four fixed laws.
    count_laws={k:count.design(k) for k in LAWS}
    risk={}
    for method,t in tf.items():
        ee,ww=(count,count_laws) if method.startswith('count_') else (e,laws)
        risk[method]={k:pair(*design_risk(ee,t,w)) for k,w in ww.items()}
    bounds={}
    for k,v in lf.items():
        law=k.removeprefix('count_')
        elig=[z[law] for m,z in risk.items() if (m.startswith('count_') or not k.startswith('count_'))]
        u=min(Fraction(z['hi_rational']) for z in elig)
        assert v<=u,(design,n1,k,float(v),float(u))
        bounds[k]=pair(v,u)
    meta={'design':design,'n1':n1,'gate':'enabled','compact_enabled':compact_enabled,
          'risk_class_bounds':bounds,'policy':pf,'audit':mf,'design_risk':risk,
          'lr_seconds':lmeta['lr_seconds'],'fit_seconds':perf_counter()-start}
    save(path,tf,meta)
    print('conditional',tag(design),n1,round(meta['fit_seconds'],3),flush=True)


def fit_pool(root, N, n, resume):
    path=pool_file(root,N,n)
    if resume and path.with_suffix('.json').exists():
        return
    start=perf_counter()
    e=Experiment(N,0,n)
    tabs={}; mf={}; lf={}; pf={}; risk={}
    if N<=192:
        m=e.design('neutral')
        tabs,mf,lf,pf=candidate_forms(e,{'neutral':m},True)
        if 'neutral_compact' not in tabs:
            raise RuntimeError(f'pooled randomized optimum missing for {(N,n)}; solve needs a retry')
    else:
        # Uniform total implies uniform observed count; exact weight lower bound.
        m=np.full(n+1,D//(n+1),dtype=np.int64)
    tabs.update(equal_tail=pooled_equal_tail(e),blw=blw(e))
    for k in ('equal_tail','blw'):
        mf[k]=check_exact(e,tabs[k]);pf[k]=k
    for name,t in tabs.items():
        risk[name]=pair(*design_risk(e,t,m))
    meta={'N':N,'n':n,'policy':pf,'audit':mf,'uniform_total_risk':risk,'fit_seconds':perf_counter()-start,
          'risk_class_bounds':{k:pair(v,min(Fraction(z['hi_rational']) for z in risk.values())) for k,v in lf.items()}}
    save(path,tabs,meta)
    print('pooled',N,n,round(meta['fit_seconds'],3),flush=True)


def task_grid(data,source):
    frames=list(synthetic_frames())+real_frames(data,source=source)[0]
    designs={f.design for f in frames}
    return [(k,i) for k in sorted(designs,key=lambda k:(sum(k[:2]),k))
            for i in allocation_weights(*k)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True); p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',default='galaxies')
    p.add_argument('--sizes',type=int,nargs='+');p.add_argument('--pool-only',action='store_true')
    p.add_argument('--cond-only',action='store_true');p.add_argument('--resume',action='store_true')
    p.add_argument('--partition',default='0/1',help='zero-based shard INDEX/TOTAL over selected tasks')
    p.add_argument('--anchor-only',action='store_true')
    a=p.parse_args()
    ix,B=map(int,a.partition.split('/')); assert 0<=ix<B
    gg=task_grid(a.data,a.source)
    if a.sizes:
        gg=[(k,i) for k,i in gg if sum(k[:2]) in a.sizes]
    if a.anchor_only:
        gg=[((24,24,16),8)]
    if not a.pool_only:
        for k,i in gg[ix::B]:
            fit_cond(a.out,k,i,a.resume)
    if not a.cond_only:
        for N,n in sorted({(sum(k[:2]),k[2]) for k,_ in gg})[ix::B]:
            fit_pool(a.out,N,n,a.resume)


if __name__=='__main__':
    main()
